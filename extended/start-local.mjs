import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const runtime = '.runtime';
mkdirSync(runtime, { recursive: true });
const passwordFile = join(runtime, 'postgres-password');
if (!existsSync(passwordFile)) {
  writeFileSync(passwordFile, randomBytes(32).toString('hex'), { flag: 'wx' });
}
const password = readFileSync(passwordFile, 'utf8').trim();
const databaseDir = join(runtime, 'postgres-data');
const { default: EmbeddedPostgres } = await import('./.runtime/pg-tools/node_modules/embedded-postgres/dist/index.js');
const { pg_ctl } = await import('./.runtime/pg-tools/node_modules/@embedded-postgres/windows-x64/dist/index.js');
const postgres = new EmbeddedPostgres({
  databaseDir, user: 'study_local', password, port: 55432, persistent: true,
  initdbFlags: ['--encoding=UTF8', '--locale=C', '--auth=scram-sha-256'],
  postgresFlags: ['-c', 'listen_addresses=127.0.0.1'],
  autoRehydrateSymlinks: true,
});
const env = {
  ...process.env,
  STUDY_LOCAL_ONLY: '1',
  DATABASE_URL: 'postgresql+psycopg2://study_local:' + password + '@127.0.0.1:55432/study_assistant',
};
const python = join(process.cwd(), '.venv', 'Scripts', 'python.exe');
let active;
let databaseStarted = false;
function run(args) {
  return new Promise((resolve, reject) => {
    active = spawn(python, args, { env, stdio: 'inherit' });
    active.once('error', reject);
    active.once('exit', code => {
      active = undefined;
      if (code === 0) resolve();
      else reject(new Error(args.join(' ') + ' exited with code ' + code));
    });
  });
}
for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => {
    active?.kill();
  });
}
try {
  if (!existsSync(join(databaseDir, 'PG_VERSION'))) await postgres.initialise();
  await postgres.start();
  databaseStarted = true;
  try { await postgres.createDatabase('study_assistant'); }
  catch (error) { if (error.code !== '42P04') throw error; }
  await run(['-m', 'alembic', 'upgrade', 'head']);
  await run(['-m', 'scripts.seed']);
  await run(['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000']);
} catch (error) {
  console.error(error ?? 'Unable to start local PostgreSQL.');
  process.exitCode = 1;
} finally {
  if (databaseStarted) {
    await new Promise(resolve => {
      const stop = spawn(pg_ctl, ['-D', databaseDir, '-m', 'fast', '-w', 'stop'], { stdio: 'inherit' });
      stop.once('error', resolve);
      stop.once('exit', resolve);
    });
  }
}

