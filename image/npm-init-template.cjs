'use strict'

const { readFile } = require('node:fs/promises')
const { createRequire } = require('node:module')
const { basename, dirname } = require('node:path')
const { promisify } = require('node:util')
const { compileFunction } = require('node:vm')
const { read } = require('read')

// npm's init modules are trusted CommonJS templates. Their inputs are values
// passed to a fixed set of bindings, independent of any object property names.
const bindings = [
  'yes', 'config', 'filename', 'dirname', 'basename', 'package',
  'prompt', '__filename', '__dirname', '__basename', 'module', 'require', 'exports',
]

async function loadTemplate (file, fallback) {
  try {
    return { file, source: await readFile(file, 'utf8') }
  } catch (error) {
    if (file === fallback || error.code !== 'ENOENT') {
      throw error
    }
    return { file: fallback, source: await readFile(fallback, 'utf8') }
  }
}

module.exports = async function initTemplate (file, data, fallback) {
  const template = await loadTemplate(file, fallback)
  const requireTemplate = createRequire(template.file)
  const templateModule = { exports: {}, filename: template.file, require: requireTemplate }
  const questions = new Map()
  const context = {
    yes: data.yes,
    config: data.config,
    filename: data.filename,
    dirname: data.dirname,
    basename: data.basename,
    package: data.package,
    __filename: template.file,
    __dirname: dirname(template.file),
    __basename: basename(template.file),
    module: templateModule,
    require: requireTemplate,
    exports: templateModule.exports,
    prompt (...args) {
      let label, defaultValue, transform
      for (const arg of args) {
        if (typeof arg === 'string') {
          if (label === undefined) {
            label = arg
          } else {
            defaultValue = arg
          }
        } else if (typeof arg === 'function') {
          transform = arg
        } else if (arg && typeof arg === 'object') {
          label = arg.prompt ?? label
          defaultValue = arg.default ?? defaultValue
          transform = arg.transform ?? transform
        }
      }
      const marker = Symbol()
      questions.set(marker, { label, defaultValue, transform })
      return marker
    },
  }

  const initialize = compileFunction(template.source, bindings, { filename: template.file })
  initialize.call(context, ...bindings.map(key => context[key]))

  async function resolveValue (value, key) {
    if (typeof value === 'function') {
      const fn = value.length ? promisify(value) : value
      return resolveValue(await fn.call(context), key)
    }
    const question = questions.get(value)
    if (question) {
      for (;;) {
        const answer = await read({
          prompt: (question.label ?? key) + ':',
          default: question.defaultValue ?? context[key],
        })
        try {
          const result = question.transform ? await question.transform(answer) : answer
          if (result instanceof Error && result.notValid) {
            throw result
          }
          return result
        } catch (error) {
          if (!error.notValid) {
            throw error
          }
          console.log(error.message)
        }
      }
    }
    if (value && typeof value === 'object') {
      for (const child of Object.keys(value)) {
        value[child] = await resolveValue(value[child], child)
      }
    }
    return value
  }

  return resolveValue(templateModule.exports)
}
