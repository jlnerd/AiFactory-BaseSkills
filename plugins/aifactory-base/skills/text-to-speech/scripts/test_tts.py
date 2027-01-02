"""Offline tests: `uv run --with pyyaml python test_tts.py` (rendering needs ffmpeg)."""

import math
import os
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

import pages
import speech
import tts

try:
    import yaml
except ImportError:
    yaml = None

needs_yaml = unittest.skipUnless(yaml, "needs pyyaml")

PAGE = """---
title: ignored
---
# The Door

Mara stopped at the [door](https://example.com/door).[^1] It was __not__ locked, see PR #12.

"Who is there?" she said.

| Room | Keys |
|------|------|
| Hall | 2    |

![A floor plan](plan.png)

```python
# not a heading
print("hello")
```

[^1]: A note.
"""
CAST = """narrator: { voice: bf_emma }
characters:
  Mara: { voice: af_heart }
"""


def tone(text, voice):
    pitch = 200 + sum(map(ord, voice.voice)) % 300
    return b"".join(struct.pack("<h", int(8000 * math.sin(pitch * i / 3800)))
                    for i in range(speech.RATE // 4))


PAPER = """# A Study

<div class="paper-meta">

**Ann** · 9 min read

</div>

::: info Abstract
We test it [1, 2].
:::

## Method {#sec:method}

Errors fall by $\\alpha \\le 2$ here [@smith2020, p. 3]. Mail ann@example.com.

![Error curve](curve.svg){#fig:a width=80%}

## References

1. A. "B."

## Appendix

More.
"""


class PaperTest(unittest.TestCase):
    def test_paper_mode_reads_the_argument_only(self):
        found = pages.markdown_blocks(PAPER, paper=True)
        said = [pages.speakable(b.text) for b in found if b.kind not in pages.VISUAL]
        self.assertEqual(said, ["A Study.", "Abstract.", "We test it.", "Method.",
                                "Errors fall by alpha at most 2 here. Mail ann@example.com.",
                                "Appendix.", "More."])
        self.assertEqual([b.kind for b in found if b.kind in pages.VISUAL], ["image"])

    def test_runs_of_citation_marks_are_dropped_and_links_stay(self):
        def said(text):
            return [pages.speakable(b.text) for b in pages.markdown_blocks(text, paper=True)]

        for marks in ("[1][2]", "[1][2][3]", "[1] [2]", "[1, 2]", "[1, 2][3-5]"):
            self.assertEqual(said(f"Done {marks}."), ["Done."], marks)
        for link in ("[1](https://x)", "[2][ref]"):
            self.assertEqual(pages.paper_text(f"See {link}."), f"See {link}.")
        self.assertEqual(said("See [text][1].\n\n[1]: https://x"), ["See text."])
        self.assertIn("[1]: https://x", pages.paper_text("[1]: https://x"))
        self.assertEqual(pages.paper_text("Shown [1][2]: it works [3][4], too [5–7][8]."),
                         "Shown: it works, too.")
        self.assertEqual(pages.paper_text("See [1][2](https://x)."), "See [1][2](https://x).")


class ReferencesTest(unittest.TestCase):
    DOC = """# Guide

Intro text.

## Sources of error

Sensor drift matters.

## References

1. First source.
2. Second source.

### Primary

3. Archival letter.

## Appendix

Keep this.
"""

    def test_skip_is_default_and_preserves_prose_headings(self):
        found = pages.markdown_blocks(self.DOC)
        said = [pages.speakable(b.text) for b in found]
        self.assertEqual(said, [
            "Guide.", "Intro text.",
            "Sources of error.", "Sensor drift matters.",
            "Appendix.", "Keep this.",
        ])

    def test_common_reference_headings_and_code_blocks(self):
        for title in ("References", "5. Bibliography", "Works Cited", "How to Cite",
                      "Sources", "References and Notes", "References & Further Reading",
                      "References {#sec:refs}"):
            doc = f"# T\n\nBody.\n\n## {title}\n\nItem one.\n\n## Next\n\nAfter.\n"
            said = [pages.speakable(b.text) for b in pages.markdown_blocks(doc)]
            self.assertEqual(said, ["T.", "Body.", "Next.", "After."], title)
        code_doc = "# T\n\n```markdown\n## References\n\n1. A.\n```\n\nAfter.\n"
        self.assertEqual([b.kind for b in pages.markdown_blocks(code_doc)],
                         ["heading", "code", "text"])
        self.assertIn("## References", pages.strip_references(code_doc))

    def test_read_mode_keeps_references(self):
        found = pages.markdown_blocks(self.DOC, references="read")
        said = [pages.speakable(b.text) for b in found]
        self.assertIn("References.", said)
        self.assertIn("First source.", said)
        self.assertIn("Archival letter.", said)

    def test_summary_mode_creates_pending_block_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "guide.md"
            page.write_text(self.DOC, "utf-8")
            cast = tts.cast_for(Path(tmp) / "audio")
            made = pages.narrate(page, cast, references="summary")
            self.assertEqual([b.kind for b, _ in made.pending], ["references"])
            self.assertIn("3 entries, skipped here for listening.", made.script)
            self.assertNotIn("First source.", made.script)
            self.assertIn("Keep this.", made.script)
            prompt = pages.describe(made.pending)
            self.assertIn("references: highlight the main types of sources", prompt)
            block_id = made.pending[0][0].id
            made = pages.narrate(page, cast, {block_id: "Draws on three primary and secondary sources."},
                                 references="summary")
            self.assertEqual(made.pending, [])
            self.assertIn("Narrator: Draws on three primary and secondary sources.", made.script)

    def test_paper_mode_respects_references_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "paper.md"
            page.write_text(PAPER, "utf-8")
            cast = tts.cast_for(Path(tmp) / "audio")
            made = pages.narrate(page, cast, paper=True, references="summary")
            self.assertEqual([b.kind for b, _ in made.pending], ["image", "references"])
            self.assertIn("1 entry, skipped here for listening.", made.script)
            self.assertIn("Appendix.", made.script)

    def test_html_references_skip_and_summary(self):
        html = ("<html><body><h1>Title</h1><p>Body.</p>"
                "<h2>References</h2><ol><li>Ref one.</li><li>Ref two.</li></ol>"
                "<h2>Appendix</h2><p>End.</p></body></html>")
        self.assertEqual([b.text for b in pages.html_blocks(html)],
                         ["Title", "Body.", "Appendix", "End."])
        summary = pages.html_blocks(html, references="summary")
        self.assertEqual([b.kind for b in summary], ["heading", "text", "references", "heading", "text"])
        self.assertIn("2 entries", summary[2].text)



class PageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.tmp)
        self.audio = Path("audio")
        self.page = self.write("docs/door.md", PAGE)

    def write(self, name, text):
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")
        return path

    def build(self, **options):
        return tts.build(self.page, self.audio, tts.cast_for(self.audio), options.get("dialogue"))

    def note(self, notes):
        self.write("audio/notes/docs/door.yml",
                   "".join(f"{k}: |\n" + "".join(f"  {x}\n" for x in v.splitlines())
                           for k, v in notes.items()))

    @needs_yaml
    def test_wording_is_kept_and_markup_dropped(self):
        script = self.build().script
        self.assertIn("Narrator: Mara stopped at the door. It was not locked, see PR number 12.",
                      script)
        self.assertIn("title: The Door", script)
        self.assertNotIn("example.com", script)
        self.assertNotIn("print", script)
        self.assertNotIn("A note", script)
        speech.parse(script, tts.cast_for(self.audio))  # nothing unspeakable is left

    @needs_yaml
    def test_shown_blocks_wait_for_words_then_use_them(self):
        made = self.build()
        self.assertEqual([b.kind for b, _ in made.pending], ["table", "image", "code"])
        self.assertIn("Narrator: Room: Hall. Keys: 2.", made.script)
        self.note({b.id: f"About the {b.kind}." for b, _ in made.pending})
        made = self.build()
        self.assertEqual(made.pending, [])
        self.assertIn("Narrator: About the image.", made.script)
        self.assertNotIn("Room:", made.script)
        self.write("docs/door.md", PAGE.replace("| Hall | 2    |", "| Hall | 3    |"))
        self.assertEqual([b.kind for b, _ in self.build().pending], ["table"])

    @needs_yaml
    def test_dialogue_is_labelled_without_changing_a_word(self):
        self.write("audio/cast.yml", CAST)
        (line,) = [b for b, need in self.build().pending if need == "speakers"]
        self.note({line.id: 'Mara: "Who is there?"\nNarrator: she said.'})
        self.assertIn('Mara: "Who is there?"', self.build().script)
        self.note({line.id: "Mara: Who goes there?\nNarrator: she said."})
        with self.assertRaisesRegex(speech.ScriptError, "exact words"):
            self.build()

    @needs_yaml
    def test_quotes_stay_with_the_narrator_without_a_cast(self):
        self.assertNotIn("speakers", [need for _, need in self.build().pending])

    @needs_yaml
    def test_speaker_labels_in_the_page_are_used(self):
        self.write("audio/cast.yml", CAST)
        self.write("docs/door.md", "# Talk\n\nMara: Hello there.\n")
        self.assertIn("Mara: Hello there.", self.build().script)

    @needs_yaml
    def test_player_goes_under_the_title_and_leaves_the_text_alone(self):
        before = speech.body(self.page.read_text())
        script = self.build().script
        self.assertEqual(pages.add_player(self.page, "door.mp3", "door.txt"), "added")
        text = self.page.read_text()
        self.assertLess(text.index("# The Door"), text.index("<audio"))
        self.assertLess(text.index("<audio"), text.index("Mara stopped"))
        self.assertEqual(speech.body(text), before)
        self.assertEqual(self.build().script, script)
        self.assertEqual(pages.add_player(self.page, "door.mp3", "door.txt"), "unchanged")
        self.assertEqual(pages.add_player(self.page, "new.mp3", "new.txt"), "updated")
        self.assertEqual(self.page.read_text().count("<audio"), 1)

    def test_a_page_with_its_own_player_is_left_alone(self):
        page = self.write("a.md", '# A\n\n<PodcastPlayer src="/a.mp3" />\n')
        self.assertEqual(pages.add_player(page, "a.mp3", "a.txt"), "has its own player")

    @needs_yaml
    def test_html(self):
        page = self.write("a.html", "<html><head><title>T</title></head><body><nav>Menu</nav>"
                          "<h1>A page</h1><p>One &amp; <b>two</b>.</p><table><tr><td>9</td></tr>"
                          "</table><script>x()</script></body></html>")
        made = tts.build(page, self.audio, tts.cast_for(self.audio), None)
        self.assertIn("Narrator: One & two.", made.script)
        self.assertNotIn("Menu", made.script)
        self.assertEqual([b.kind for b, _ in made.pending], ["table"])
        self.assertEqual(pages.add_player(page, "a.mp3", "a.txt", link_only=True), "added")
        self.assertIn('</h1>\n<!-- tts-player -->\n<p>', page.read_text())
        self.assertEqual(tts.build(page, self.audio, tts.cast_for(self.audio), None).script,
                         made.script)

    @needs_yaml
    @unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
    def test_render_and_status(self):
        cast = tts.cast_for(self.audio)
        with self.assertRaisesRegex(speech.ScriptError, "needs your words"):
            tts.render(self.page, self.audio, cast, synth=tone)
        out = self.audio / "out"
        self.assertEqual(tts.problem(self.page, self.audio, cast, out), "not recorded")
        target = tts.render(self.page, self.audio, cast, skip_pending=True, synth=tone)
        self.assertTrue(target.with_suffix(".txt").is_file())
        self.assertEqual(tts.problem(self.page, self.audio, cast, out), "")
        self.write("docs/door.md", PAGE.replace("stopped", "waited"))
        self.assertEqual(tts.problem(self.page, self.audio, cast, out), "the page changed")


class SpokenNormalizationTest(unittest.TestCase):
    @needs_yaml
    def test_tilde_and_approx_marks(self):
        self.assertEqual(speech.spoken("It took ~1.3 years."),
                         "It took approximately 1.3 years.")
        self.assertEqual(speech.spoken("Gain is ~ 50 and cost is ~$100."),
                         "Gain is approximately 50 and cost is approximately $100.")
        self.assertEqual(speech.spoken("Roughly ≈10 or ≈ 2.5."),
                         "Roughly approximately 10 or approximately 2.5.")
        # Unix paths are not approximations.
        self.assertEqual(speech.spoken("See ~/docs."), "See ~/docs.")

    @needs_yaml
    def test_roman_numeral_compounds(self):
        self.assertEqual(speech.spoken("III-Nitride lasers"), "3 nitride lasers")
        self.assertEqual(speech.spoken("III-nitride and III-nitrides"), "3 nitride and 3 nitrides")
        self.assertEqual(speech.spoken("III-V and II-VI and IV-VI"), "3 5 and 2 6 and 4 6")
        self.assertEqual(speech.spoken("III-Vs and III-N"), "3 5s and 3 N")
        self.assertEqual(speech.spoken("Use an I-beam."), "Use an I-beam.")

    @needs_yaml
    def test_units_after_numbers(self):
        self.assertEqual(speech.spoken("Emit at 550 nm."), "Emit at 550 nanometers.")
        self.assertEqual(speech.spoken("Shift of 1 nm vs 1.0 nm."),
                         "Shift of 1 nanometer vs 1.0 nanometers.")
        self.assertEqual(speech.spoken("400–550 nm band at ~1.3 mW"),
                         "400 to 550 nanometers band at approximately 1.3 milliwatts")
        self.assertEqual(speech.spoken("550nm, 10 µm, 2.5 GHz, 25 °C, -3.5 dB"),
                         "550 nanometers, 10 micrometers, 2.5 gigahertz, 25 degrees Celsius, "
                         "-3.5 decibels")
        self.assertEqual(speech.spoken("Loss is 10 cm⁻¹."), "Loss is 10 inverse centimeters.")

    @needs_yaml
    def test_composable_si_units_powers_and_ratios(self):
        self.assertEqual(
            speech.spoken("5 pJ, 10 nF, 2 µT, 1 mK, 10^18 cm⁻³"),
            "5 picojoules, 10 nanofarads, 2 microteslas, 1 millikelvin, "
            "10 to the 18 per cubic centimeter",
        )
        self.assertEqual(
            speech.spoken("2 mA/cm² and 1 kW/cm² and 3 dB/cm and 5 W/K"),
            "2 milliamps per square centimeter and 1 kilowatt per square centimeter "
            "and 3 decibels per centimeter and 5 watts per kelvin",
        )
        self.assertEqual(
            speech.spoken("1 ps/nm and 2 MV/cm and 1 nm/°C"),
            "1 picosecond per nanometer and 2 megavolts per centimeter "
            "and 1 nanometer per degree Celsius",
        )
        # Bare ambiguous single-letter units should not be clobbered.
        self.assertEqual(speech.spoken("Table 1 A and $50K"), "Table 1 A and $50K")

    @needs_yaml
    def test_scientific_notation_operators_refs_and_doping(self):
        self.assertEqual(
            speech.spoken("1.5×10⁻¹⁸ and 10⁻³ and 2e-6"),
            "1.5 times 10 to the minus 18 and 10 to the minus 3 and 2 times 10 to the minus 6",
        )
        self.assertEqual(
            speech.spoken("±0.5, ≤10, ≥2, ≪1, ≫5, 2×2, 2x2"),
            "plus or minus 0.5, at most 10, at least 2, much less than 1, much greater than 5, "
            "2 by 2, 2 by 2",
        )
        self.assertEqual(
            speech.spoken("See §3.2, Fig. 1, and Figs. 2."),
            "See section 3.2, Figure 1, and Figures 2.",
        )
        self.assertEqual(
            speech.spoken("n-GaN on p-DBR and i-InP"),
            "n G A N on p D B R and i I N P",
        )

    @needs_yaml
    def test_vowelless_acronym_heuristic(self):
        self.assertEqual(
            speech.spoken("PWM, DSPs, LPCVD, and PCBs"),
            "P W M, D S Ps, L P C V D, and P C Bs",
        )
        # Words with vowels or Y, and abbreviations like ST/DR, stay untouched.
        self.assertEqual(
            speech.spoken("CMOS, FPGA, and BY DRY ST"),
            "CMOS, FPGA, and BY DRY ST",
        )

    @needs_yaml
    def test_shared_acronym_index_and_case_sensitivity(self):
        self.assertEqual(speech.spoken("AI said MAIN"), "A I said MAIN")
        self.assertEqual(speech.spoken("A VCSEL with AlGaN/GaN DBRs"),
                         "A vix-ell with al-gan/G A N D B Rs")
        self.assertEqual(speech.spoken("The TTS API outputs PCM."),
                         "The T T S A P I outputs P C M.")

    @needs_yaml
    def test_cast_pronounce_overrides_defaults(self):
        overrides = {
            "VCSEL": "vixel",
            "≈": "about",
            "cm⁻¹": "inverse centimetres",
            "III-Nitride": "three nitride",
            "550 nm": "five fifty nanometers",
        }
        self.assertEqual(
            speech.spoken("III-Nitride VCSEL at 550 nm, ≈10 cm⁻¹.", overrides),
            "three nitride vixel at five fifty nanometers, about 10 inverse centimetres.",
        )

    @needs_yaml
    def test_show_spoken_flag_keeps_transcript_unchanged(self):
        import io
        from contextlib import redirect_stdout

        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "optics.md"
            page.write_text("# Optics\n\nA III-Nitride laser lasts ~1.3 years at 550 nm.\n",
                            "utf-8")
            plain_out = io.StringIO()
            with redirect_stdout(plain_out):
                tts.main(["--audio", str(Path(tmp) / "audio"), "show", str(page)])
            self.assertIn("III-Nitride laser lasts ~1.3 years at 550 nm.", plain_out.getvalue())

            spoken_out = io.StringIO()
            with redirect_stdout(spoken_out):
                tts.main(["--audio", str(Path(tmp) / "audio"), "show", "--spoken", str(page)])
            self.assertIn("3 nitride laser lasts approximately 1.3 years at 550 nanometers.",
                          spoken_out.getvalue())

    @needs_yaml
    def test_audit_reports_unaddressed_tokens_and_strict_mode(self):
        import io
        from contextlib import redirect_stdout

        with tempfile.TemporaryDirectory() as tmp:
            clean_page = Path(tmp) / "clean.md"
            clean_page.write_text("# Optics\n\nA VCSEL lasts ~1.3 years at 550 nm with PWM.\n",
                                  "utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                rc = tts.main(["--audio", str(Path(tmp) / "audio"), "audit", "--strict",
                               str(clean_page)])
            self.assertEqual(rc, 0)
            self.assertIn("nothing flagged", out.getvalue())

            noisy_page = Path(tmp) / "noisy.md"
            noisy_page.write_text(
                "# Draft\n\nCMOS uses AlGaInP at 50 Torr with δ loss.\n", "utf-8"
            )
            out = io.StringIO()
            with redirect_stdout(out):
                rc = tts.main(["--audio", str(Path(tmp) / "audio"), "audit", str(noisy_page)])
            self.assertEqual(rc, 0)
            text = out.getvalue()
            self.assertIn("CMOS", text)
            self.assertIn("AlGaInP", text)
            self.assertIn("50 Torr", text)
            self.assertIn("δ", text)

            with redirect_stdout(io.StringIO()):
                rc_strict = tts.main(["--audio", str(Path(tmp) / "audio"), "audit", "--strict",
                                      str(noisy_page)])
            self.assertEqual(rc_strict, 1)

    @needs_yaml
    def test_inline_latex_cleanup_and_backslash_rejection(self):
        doc = (
            "# Paper\n\n"
            r"WPE hit $13.4\%$ ($3\,\mu\mathrm{m}$, $\eta_d = 64.6\%$, "
            r"$\alpha_i = 11 \pm 6\text{ cm}^{-1}$), $3.9^\circ$ and $65\text{ }^\circ\text{C}$, "
            r"$10{,}000\text{ h}$, and $5\,\mu\mathrm{s}$."
        )
        found = pages.markdown_blocks(doc, paper=True)
        transcript = pages.speakable(found[1].text)
        self.assertEqual(
            transcript,
            "WPE hit 13.4% (3 µm, eta d equals 64.6%, alpha i equals 11 plus or minus 6 cm⁻¹), "
            "3.9° and 65°C, 10,000 h, and 5 µs.",
        )
        spoken = speech.spoken(transcript)
        self.assertEqual(
            spoken,
            "W P E hit 13.4% (3 micrometers, eta d equals 64.6%, alpha i equals 11 plus or minus "
            "6 inverse centimeters), 3.9 degrees and 65 degrees Celsius, 10,000 h, and "
            "5 microseconds.",
        )
        self.assertNotIn("\\", spoken)
        # Standalone degree singular vs plural
        self.assertEqual(speech.spoken("1° and 3.9° and 25 °C"),
                         "1 degree and 3.9 degrees and 25 degrees Celsius")
        # Raw backslashes are flagged by audit_text and rejected by parse()
        self.assertIn("\\", speech.audit_text(r"13.4\% and 3 \mum")["symbols"])
        with self.assertRaisesRegex(speech.ScriptError, "backslash"):
            speech.parse(
                "---\ntitle: T\nsource: s.md\n---\nNarrator: 13.4\\%\n",
                tts.cast_for(Path("nonexistent-audio-dir")),
            )


if __name__ == "__main__":
    unittest.main()
