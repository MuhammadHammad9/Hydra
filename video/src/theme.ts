import {loadFont as loadArchivo} from "@remotion/google-fonts/ArchivoBlack";
import {loadFont as loadInter} from "@remotion/google-fonts/Inter";
import {loadFont as loadMono} from "@remotion/google-fonts/JetBrainsMono";

export const HEAD = loadArchivo("normal", {weights: ["400"], subsets: ["latin"]}).fontFamily;
export const BODY = loadInter("normal", {weights: ["400", "600", "800"], subsets: ["latin"]}).fontFamily;
export const MONO = loadMono("normal", {weights: ["400", "700"], subsets: ["latin"]}).fontFamily;

export const C = {
  bg: "#0a0b0d",
  panel: "#13151a",
  panel2: "#1b1e24",
  ink: "#f1eee6",
  muted: "#8b919a",
  line: "#2a2e36",
  accent: "#ff4f1f",
  yellow: "#ffc53d",
  green: "#4ade80",
  blue: "#60a5fa",
  red: "#f87171",
};

export const FPS = 30;
export const sec = (s: number) => Math.round(s * FPS);
