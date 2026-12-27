export const SAMPLE_RATE: 24000;
export interface SpeakOptions {
  /** default "female" */
  voice?: "female" | "male";
  /** 0.5 to 2, default 1 */
  speed?: number;
}
export class Pingo {
  private constructor();
  readonly language: "pt" | "en";
  readonly sampleRate: 24000;
  static load(language?: "pt" | "en", options?: { url?: string | URL }): Promise<Pingo>;
  stream(text: string, options?: SpeakOptions): Generator<Int16Array, void, void>;
  speak(text: string, options?: SpeakOptions): Int16Array;
  wav(text: string, options?: SpeakOptions): Blob;
}
