// One page per skill, built from its SKILL.md so the docs can't drift from the pack.
import { readFileSync, readdirSync } from 'node:fs'
import { join, posix } from 'node:path'

const root = join(import.meta.dirname, '../..')
const skills = 'plugins/aifactory-base/skills'
const blob = 'https://github.com/jlnerd/AiFactory-BaseSkills/blob/main/'

// Links to another skill go to its page here; links to other files go to GitHub.
function rewrite(name, to) {
  const [path, anchor] = to.split('#')
  const target = posix.join(skills, name, path)
  const other = new RegExp(`^${skills}/([^/]+)/SKILL\\.md$`).exec(target)
  return (other ? `./${other[1]}` : blob + target) + (anchor ? `#${anchor}` : '')
}

export default {
  watch: [`../../${skills}/*/SKILL.md`],
  paths() {
    return readdirSync(join(root, skills)).sort().map((name) => {
      const text = readFileSync(join(root, skills, name, 'SKILL.md'), 'utf8')
      const [, front, body] = /^---\n([\s\S]*?)\n---\n([\s\S]*)$/.exec(text)
      const description = /^description: (.*)$/m.exec(front)[1]
      const manual = /^disable-model-invocation: true$/m.test(front)
      const linked = body
        .replace(/<!--[\s\S]*?-->\n*/g, '')
        .replace(/\]\((?!https?:|#|mailto:)([^)\s]+)\)/g, (_, to) => `](${rewrite(name, to)})`)
      const titled = /^\s*# /.test(linked) ? linked : `# ${name}\n\n${linked}`
      const how = manual ? 'You start it yourself' : 'Claude picks it up when a task matches, or you run it'
      const intro = [
        `> **When to use it:** ${description}`,
        `> ${how}: \`/aifactory-base:${name}\`. This page is generated from [SKILL.md](${blob}${skills}/${name}/SKILL.md).`,
      ].join('\n>\n')
      const content = titled.replace(/^(\s*# .*\n)/, `$1\n${intro}\n`)
      // v-pre: any {{ }} in a skill is text, not a Vue expression.
      return { params: { skill: name }, content: `::::: v-pre\n${content}\n:::::\n` }
    })
  },
}
