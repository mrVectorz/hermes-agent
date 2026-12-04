import { writeSync } from 'node:fs'

import { useContext, useEffect } from 'react'
import stripAnsi from 'strip-ansi'

import { CLEAR_TERMINAL_TITLE, OSC, osc } from '../termio/osc.js'
import { TerminalWriteContext } from '../useTerminalNotification.js'

const SPINNER = '⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'
const SAVE_TITLE = '\x1b[22;0t'
const RESTORE_TITLE = CLEAR_TERMINAL_TITLE + '\x1b[23;0t'
// eslint-disable-next-line no-control-regex -- title text must not terminate the OSC sequence.
const cleanTitle = (title: string): string => stripAnsi(title).replace(/[\u0000-\u001f\u007f-\u009f]/g, '')

/**
 * Declaratively set the terminal tab/window title.
 *
 * Pass a single string to set both the tab and window title (OSC 0).
 * Pass `{ tab, window }` to set them independently: the short `tab` string
 * goes to OSC 1 (icon/tab label) and the longer `window` string goes to
 * OSC 2 (window title bar). This matters for terminals like Apple
 * Terminal.app whose narrow background tabs truncate the title from the
 * left — a single long OSC 0 string leaves only the tail visible, while a
 * separate short OSC 1 keeps the session name readable.
 *
 * Pass `null` to opt out. The original title is restored on opt-out and exit.
 * `spinning` prefixes the title with an animated busy indicator.
 *
 * On Windows, uses `process.title` (classic conhost doesn't support OSC).
 */
export function useTerminalTitle(title: string | TerminalTitlePair | null, spinning = false): void {
  const writeRaw = useContext(TerminalWriteContext)
  const enabled = title !== null && process.stdout.isTTY && process.env.TERM !== 'dumb'
  const tab = typeof title === 'string' ? '' : (title?.tab ?? '')
  const window = typeof title === 'string' ? title : (title?.window ?? '')

  useEffect(() => {
    if (!enabled || !writeRaw) {
      return
    }

    const previous = process.title

    const restore = () => {
      if (process.platform === 'win32') {
        process.title = previous
      } else {
        try {
          writeSync(process.stdout.fd, RESTORE_TITLE)
        } catch {
          // A closed terminal no longer has a title to restore.
        }
      }
    }

    if (process.platform !== 'win32') {
      writeRaw(SAVE_TITLE)
    }

    process.once('exit', restore)

    return () => {
      process.off('exit', restore)
      restore()
    }
  }, [enabled, writeRaw])

  useEffect(() => {
    if (!enabled || !writeRaw) {
      return
    }

    const short = cleanTitle(tab)
    const long = cleanTitle(window)
    let frame = 0

    const update = () => {
      const prefix = spinning ? `${SPINNER[frame++ % SPINNER.length]} ` : ''

      if (process.platform === 'win32') {
        process.title = prefix + (long || short)
      } else if (short && long) {
        writeRaw(osc(OSC.SET_ICON, prefix + short) + osc(OSC.SET_TITLE, prefix + long))
      } else {
        writeRaw(osc(OSC.SET_TITLE_AND_ICON, prefix + (long || short)))
      }
    }

    update()

    if (spinning) {
      const timer = setInterval(update, 150).unref()

      return () => clearInterval(timer)
    }
  }, [enabled, spinning, tab, window, writeRaw])
}

export interface TerminalTitlePair {
  /** Short title for the tab/icon label (OSC 1). */
  tab?: string
  /** Full title for the window title bar (OSC 2). */
  window?: string
}
