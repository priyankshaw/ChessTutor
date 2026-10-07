// Browser output is disposable; make the directory on a fresh checkout too.
import { mkdirSync } from 'node:fs';

mkdirSync(new URL('../../artifacts/', import.meta.url), { recursive: true });
