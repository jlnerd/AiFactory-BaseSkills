import { defineConfig } from 'vitepress'
import { groups } from './skills.mts'

export default defineConfig({
  base: '/AiFactory-BaseSkills/',
  lang: 'en-US',
  title: 'AiFactory BaseSkills',
  description: 'Claude Code skills for running an AI software factory, from idea to merged code.',
  cleanUrls: true,
  // Skill pages are built from SKILL.md, where <placeholders> are text, not HTML.
  markdown: { html: false },
  themeConfig: {
    nav: [
      { text: 'Guide', link: '/guide/how-it-works' },
      { text: 'Architecture', link: '/guide/architecture' },
      { text: 'Skills', link: '/skills/' },
    ],
    sidebar: [
      { text: 'Guide', items: [
        { text: 'Install', link: '/guide/install' },
        { text: 'How it works', link: '/guide/how-it-works' },
        { text: 'Architecture', link: '/guide/architecture' },
        { text: 'All skills', link: '/skills/' },
      ] },
      ...groups.map(({ text, skills }) => ({
        text,
        items: skills.map((name) => ({ text: name, link: `/skills/${name}` })),
      })),
    ],
    outline: [2, 3],
    search: { provider: 'local' },
    socialLinks: [{ icon: 'github', link: 'https://github.com/jlnerd/AiFactory-BaseSkills' }],
    footer: { message: '<a href="https://github.com/sponsors/jlnerd">Sponsor this work</a> · Apache License 2.0' },
  },
})
