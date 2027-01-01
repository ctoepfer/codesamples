// SPDX-License-Identifier: Apache-2.0
import en from "./en.json";

export type Strings = typeof en;

export function useStrings(): Strings {
  return en;
}
