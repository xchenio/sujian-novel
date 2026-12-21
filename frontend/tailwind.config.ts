import type { Config } from 'tailwindcss'

export default <Partial<Config>>{
  content: [
    './components/**/*.{js,vue,ts}',
    './layouts/**/*.vue',
    './pages/**/*.vue',
    './plugins/**/*.{js,ts}',
    './app.vue',
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          'Inter',
          '-apple-system',
          'BlinkMacSystemFont',
          '"PingFang SC"',
          '"Hiragino Sans GB"',
          '"Microsoft YaHei"',
          'sans-serif',
        ],
        serif: [
          '"Noto Serif SC"',
          '"Source Han Serif SC"',
          '"Songti SC"',
          'STSong',
          'Georgia',
          'serif',
        ],
      },
      colors: {
        paper: {
          50: '#fcfbf9',
          100: '#faf8f5',
          200: '#f3efe8',
          300: '#e7e1d7',
        },
        ink: {
          900: '#1c1917',
          700: '#44403c',
          500: '#78716c',
          400: '#a8a29e',
        },
        accent: {
          600: '#9a3412',
          700: '#7c2d12',
          50: '#fff7ed',
          100: '#ffedd5',
        },
      },
    },
  },
}
