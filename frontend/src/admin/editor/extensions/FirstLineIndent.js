import { Extension } from '@tiptap/core'

export const FirstLineIndent = Extension.create({
  name: 'firstLineIndent',

  addGlobalAttributes() {
    return [{
      types: ['paragraph'],
      attributes: {
        firstLineIndent: {
          default: null,
          parseHTML: (element) => element.style.textIndent === '2em' ? true : null,
          renderHTML: ({ firstLineIndent }) => firstLineIndent === true ? { style: 'text-indent: 2em' } : {}
        }
      }
    }]
  }
})
