import { describe, expect, it } from "vitest";
import { uuidSchema } from "../src/ids";

describe("legacy identifier compatibility", () => {
  it.each([
    "11111111-1111-1111-1111-111111111111",
    "00000000-0000-0000-0000-000000000000",
    "FFFFFFFF-FFFF-FFFF-FFFF-FFFFFFFFFFFF",
    "550e8400-e29b-41d4-a716-446655440000",
  ])("preserves an existing identifier: %s", (id) => {
    expect(uuidSchema.parse(id)).toBe(id);
  });

  it.each([
    "",
    "not-a-uuid",
    "550e8400e29b41d4a716446655440000",
    "550e8400-e29b-41d4-a716-44665544000g",
    "550e8400-e29b-41d4-a716-446655440000\n",
  ])("rejects a malformed identifier: %s", (id) => {
    expect(uuidSchema.safeParse(id).success).toBe(false);
  });
});
