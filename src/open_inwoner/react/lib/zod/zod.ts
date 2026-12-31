/**
 * Import `z` from here, not from `zod`: the config must run before the first
 * schema is created.
 *
 * Without `jitless`, Zod tests for eval with `new Function("")` when it creates
 * an object schema, which our Content Security Policy reports as a violation.
 */
import { z } from 'zod';

z.config({ jitless: true });

export { z };
