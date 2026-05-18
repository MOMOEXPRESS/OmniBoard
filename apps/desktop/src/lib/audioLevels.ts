/** RMS mic level 0–1 from AnalyserNode. */

export function rmsFromAnalyser(analyser: AnalyserNode, scratch: Uint8Array): number {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  analyser.getByteTimeDomainData(scratch as any);
  let sum = 0;
  for (let i = 0; i < scratch.length; i++) {
    const v = (scratch[i] - 128) / 128;
    sum += v * v;
  }
  return Math.min(1, Math.sqrt(sum / scratch.length) * 4);
}

export type MicAnalyserKit = {
  stream: MediaStream;
  analyser: AnalyserNode;
  ctx: AudioContext;
  scratch: Uint8Array;
  stop: () => void;
};

/**
 * Single shared mic stream for VAD + MediaRecorder (one getUserMedia call).
 */
export async function createMicAnalyser(): Promise<MicAnalyserKit> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
    },
  });
  const ctx = new AudioContext();
  if (ctx.state === "suspended") {
    await ctx.resume();
  }
  const source = ctx.createMediaStreamSource(stream);
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 256;
  analyser.smoothingTimeConstant = 0.45;
  source.connect(analyser);
  const scratch = new Uint8Array(analyser.fftSize);
  return {
    stream,
    analyser,
    ctx,
    scratch,
    stop: () => {
      stream.getTracks().forEach((t) => t.stop());
      void ctx.close();
    },
  };
}
