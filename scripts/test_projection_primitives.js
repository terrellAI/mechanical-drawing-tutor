/* Run the original test against the fully restored offline course files. */
const path = require('node:path'), proc = require('node:child_process');
const py = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const root = proc.execFileSync(py, [path.join(__dirname,'release_support.py')], {encoding:'utf8'}).trim();
const file = path.join(root,'scripts',path.basename(__filename));
if (require.main === module) {
  const result = proc.spawnSync(process.execPath,[file,...process.argv.slice(2)],{stdio:'inherit'});
  if(result.error) throw result.error;
  process.exitCode = result.status === null ? 1 : result.status;
} else { module.exports = require(file); }
