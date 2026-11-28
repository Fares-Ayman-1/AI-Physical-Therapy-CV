// onnxruntime-web's single-threaded WebAssembly runtime fails when two runs overlap, even of different models
// ("Cannot read properties of null"): models A, B and E run after the same rep, so every run waits for the one
// before it. Checked in serial.test.ts.

type Runs = { run(feeds: Record<string, unknown>): Promise<Record<string, { data: ArrayLike<number> }>> }

let last: Promise<unknown> = Promise.resolve()

/** fn starts after every earlier queued call has finished (resolved or failed). */
export function queued<T>(fn: () => Promise<T>): Promise<T> {
  const next = last.then(fn, fn)
  last = next.catch(() => undefined)
  return next
}

/** The same session, with every run queued. */
export function serialSession<S extends Runs>(session: S): Runs {
  return { run: (feeds) => queued(() => session.run(feeds)) }
}
