import { Type } from "typebox";
import { createBadwater } from "./runtime.js";

export default function badwater(pi) {
  createBadwater(pi, Type);
}
