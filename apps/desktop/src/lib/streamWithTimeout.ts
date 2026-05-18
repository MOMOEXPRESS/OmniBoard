/** Read a fetch body with idle + overall timeouts so the UI cannot hang forever. */

export type StreamReadOptions = {
  /** Max ms with no new bytes after the first chunk. */
  idleMs?: number;
  /** Max ms before the first byte arrives. */
  firstByteMs?: number;
  /** Max ms for the entire response. */
  totalMs?: number;
  signal?: AbortSignal;
};

export class StreamTimeoutError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "StreamTimeoutError";
  }
}

function raceRead(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  ms: number,
): Promise<ReadableStreamReadResult<Uint8Array>> {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => {
      reject(new StreamTimeoutError("stream_idle"));
    }, ms);
    reader
      .read()
      .then((r) => {
        window.clearTimeout(timer);
        resolve(r);
      })
      .catch((err) => {
        window.clearTimeout(timer);
        reject(err);
      });
  });
}

export async function readTextStream(
  body: ReadableStream<Uint8Array>,
  onChunk: (accumulated: string) => void,
  opts?: StreamReadOptions,
): Promise<string> {
  const idleMs = opts?.idleMs ?? 45_000;
  const firstByteMs = opts?.firstByteMs ?? 45_000;
  const totalMs = opts?.totalMs ?? 120_000;
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let acc = "";
  const started = Date.now();
  let lastByteAt = 0;

  const guard = () => {
    if (opts?.signal?.aborted) throw new DOMException("Aborted", "AbortError");
    const now = Date.now();
    if (now - started > totalMs) {
      throw new StreamTimeoutError("Reply took too long — try again or check Ollama.");
    }
    if (!acc && now - started > firstByteMs) {
      throw new StreamTimeoutError("No reply yet — is Ollama running? Try: ollama serve");
    }
    if (acc && lastByteAt && now - lastByteAt > idleMs) {
      throw new StreamTimeoutError("Reply stalled — Ollama may still be loading the model.");
    }
  };

  try {
    for (;;) {
      guard();
      const waitMs = acc ? idleMs : firstByteMs;
      let result: ReadableStreamReadResult<Uint8Array>;
      try {
        result = await raceRead(reader, waitMs);
      } catch (err) {
        if (err instanceof StreamTimeoutError && err.message === "stream_idle") {
          guard();
        }
        throw err instanceof StreamTimeoutError
          ? new StreamTimeoutError(
              acc
                ? "Reply stalled — Ollama may still be loading the model."
                : "No reply yet — is Ollama running? Try: ollama serve",
            )
          : err;
      }
      const { done, value } = result;
      if (done) break;
      if (value?.length) {
        lastByteAt = Date.now();
        acc += decoder.decode(value, { stream: true });
        onChunk(acc);
      }
    }
    return acc;
  } finally {
    try {
      await reader.cancel();
    } catch {
      /* ignore */
    }
  }
}
