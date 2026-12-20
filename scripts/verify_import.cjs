// Verify a contract via the application's real TXT import in an isolated browser.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const { createRequire } = require('node:module');
const os = require('node:os');
const path = require('node:path');

function loadChromium(appRoot) {
    const bundled = path.join(os.homedir(), '.cache', 'codex-runtimes', 'codex-primary-runtime',
        'dependencies', 'node', 'node_modules', 'playwright');
    if (process.env.GCM_PLAYWRIGHT_MODULE) return require(path.resolve(process.env.GCM_PLAYWRIGHT_MODULE)).chromium;
    if (fs.existsSync(bundled)) return require(bundled).chromium;
    return createRequire(path.join(appRoot, 'package.json'))('playwright').chromium;
}

function serveApp(appRoot) {
    const contentTypes = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css' };
    return http.createServer((request, response) => {
        const url = new URL(request.url, 'http://localhost');
        if (url.pathname === '/js/firebase-runtime-config.js') {
            response.writeHead(200, { 'Content-Type': 'text/javascript' }).end();
            return;
        }
        const pathname = url.pathname === '/' ? '/index.html' : url.pathname;
        if (!/^\/(?:index\.html|(?:js|css|vendor)\/[a-zA-Z0-9._/-]+)$/.test(pathname)) {
            response.writeHead(404).end();
            return;
        }
        const file = path.resolve(appRoot, '.' + pathname);
        if (!file.startsWith(appRoot + path.sep)) {
            response.writeHead(404).end();
            return;
        }
        fs.readFile(file, (error, body) => {
            if (error) {
                response.writeHead(404).end();
                return;
            }
            response.writeHead(200, { 'Content-Type': contentTypes[path.extname(file)] || 'application/octet-stream' });
            response.end(body);
        });
    });
}

async function verify(appRoot, file, options) {
    assert.ok(fs.existsSync(path.join(appRoot, 'index.html')), 'Expected the application root with index.html');
    const raw = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(fs.readFileSync(file));
    const expected = JSON.parse(raw);
    const meta = expected.$contract;
    delete expected.$contract;
    const inventory = options.manifest ? JSON.parse(fs.readFileSync(options.manifest, 'utf8')) : null;
    const rows = inventory?.entries && !Array.isArray(inventory.entries) ? inventory.entries : null;
    const source = rows ? inventory.shortName : null;
    const short = options.short || source || meta?.shortName || 'IMPORT_CHECK';
    const key = meta ? meta.shortName : short.trim().toUpperCase();
    const full = meta ? meta.name : options.name || 'Contract import verification';
    for (const name of [short, source].filter(Boolean)) assert.equal(name.toUpperCase(), key.toUpperCase(), 'shortName mismatch');
    if (options.name) assert.equal(full, options.name);
    const ids = Object.keys(expected);
    if (inventory) assert.deepEqual(Object.keys(rows || inventory).sort(), [...ids].sort());
    if (rows) for (const id of ids) assert.equal(expected[id].title, rows[id].expectedTitle, id + ' source title');
    assert.ok(ids.length, 'Expected a nonempty contract');
    const chromium = loadChromium(appRoot);
    const server = serveApp(appRoot);
    await new Promise((resolve, reject) => {
        server.once('error', reject);
        server.listen(0, '127.0.0.1', resolve);
    });

    let browser;
    try {
        const windowsBrowsers = [
            [process.env.ProgramFiles, 'Google/Chrome/Application/chrome.exe'],
            [process.env['ProgramFiles(x86)'], 'Microsoft/Edge/Application/msedge.exe']
        ];
        const installedBrowser = windowsBrowsers
            .filter(([directory]) => directory)
            .map(([directory, relative]) => path.join(directory, relative))
            .find(file => fs.existsSync(file));
        const executablePath = process.env.GCM_BROWSER_EXECUTABLE || installedBrowser;
        browser = await chromium.launch({ headless: true, executablePath });
        const context = await browser.newContext({ serviceWorkers: 'block' });
        const origin = 'http://127.0.0.1:' + server.address().port;
        await context.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
        const page = await context.newPage();
        page.setDefaultTimeout(10000);
        const errors = [];
        page.on('pageerror', error => errors.push(error.message));
        await page.goto(origin);
        await page.evaluate(() => window.contractAppReady);

        async function importNew(filename, embedded, label, title, count) {
            await page.locator('button[title="导入合同数据"]').click();
            const [chooser] = await Promise.all([
                page.waitForEvent('filechooser'),
                page.locator('#importMenu').getByRole('button', { name: '新合同导入', exact: true }).click()
            ]);
            await chooser.setFiles(filename);
            const dialog = page.locator('.custom-dialog-content');
            const ok = dialog.getByRole('button', { name: '确定', exact: true });
            if (!embedded) {
                for (const text of [label, title]) {
                    await dialog.locator('input').fill(text);
                    await ok.click();
                }
            }
            await dialog.getByText('将新增', { exact: false }).waitFor();
            const confirmation = await dialog.innerText();
            assert.ok(confirmation.includes('「' + title + '」及其 ' + count + ' 条条款'), confirmation);
            await ok.click();
            await page.waitForFunction(k => activeContractKey === k && contracts[k]?.data, label);
        }
        if (options.related) {
            const related = JSON.parse(fs.readFileSync(options.related, 'utf8'));
            const info = related.$contract;
            assert.ok(info?.name && info.shortName && info.shortName !== key, 'related TXT needs distinct $contract metadata');
            await importNew(options.related, true, info.shortName, info.name, Object.keys(related).length - 1);
        }
        await importNew(file, !!meta, key, full, ids.length);
        const imported = await page.evaluate(k => contracts[k].data, key);
        assert.deepEqual(await page.evaluate(k => [contracts[k].shortName, contracts[k].title], key), [key, full]);
        assert.deepEqual(Object.keys(imported).sort(), [...ids].sort());
        const fieldMismatches = await page.evaluate(({ imported, expected }) => {
            const mismatches = [];
            const template = document.createElement('template');
            function normalizedHtml(html) {
                template.innerHTML = html;
                return template.innerHTML;
            }
            for (const [id, clause] of Object.entries(expected)) {
                for (const field of ['title', 'content', 'translation', 'translation_tc']) {
                    const actual = imported[id][field];
                    const wanted = clause[field] || '';
                    // Saving the rendered document can normalize valid HTML, such as adding <tbody>.
                    if (actual !== wanted && (field === 'title' || typeof actual !== 'string' ||
                        normalizedHtml(actual) !== normalizedHtml(wanted))) {
                        mismatches.push(id + ' field ' + field);
                    }
                }
            }
            return mismatches;
        }, { imported, expected });
        assert.deepEqual(fieldMismatches, [], 'Imported fields differed');
        const renderingMismatches = await page.evaluate(data => {
            const mismatches = [];
            function check(node, source, label) {
                const template = document.createElement('div');
                template.innerHTML = sanitizeHtml(source);
                if (!node || node.textContent !== template.textContent ||
                    node.querySelectorAll('table, tr, td, th').length !== template.querySelectorAll('table, tr, td, th').length) {
                    mismatches.push(label);
                }
            }
            for (const [id, clause] of Object.entries(data)) {
                const section = document.getElementById('clause-' + id);
                const heading = section?.querySelector('h2');
                check(heading, clause.title, id + ' title');
                check(section?.querySelector('.clause-text'), clause.content, id + ' content');
                if (!heading) continue;
                heading.click();
                const ref = () => document.querySelector('#refContent .ref-card-body > div');
                if (currentRefId !== id || currentRefMode !== 'trans') mismatches.push(id + ' translation target');
                check(ref(), clause.translation || '', id + ' simplified display');
                const toggle = document.getElementById('btnLangToggle');
                toggle.click();
                check(ref(), clause.translation_tc || clause.translation || '', id + ' traditional display');
                toggle.click();
            }
            return mismatches;
        }, expected);
        assert.deepEqual(renderingMismatches, [], 'Rendered title, original text, or translation differed');
        const bookmarks = await page.evaluate(() => {
            const labels = Array.from(document.querySelectorAll('#navList .nav-item .label-text'));
            if (labels.length !== savedBookmarks.length) throw new Error("bookmark count mismatch");
            return savedBookmarks.map(({ id, label }, i) => {
                const div = document.createElement('div');
                div.innerHTML = label;
                return [id, label, labels[i]?.textContent === div.textContent];
            });
        });
        assert.deepEqual(bookmarks.sort(), ids.map(id => [id, expected[id].title, true]).sort(), 'default bookmarks');
        const links = rows ? inventory.links || [] : [];
        for (const { from, to, item, contract = key } of links) {
            if (item) {
                await page.waitForFunction(({ from, item }) => {
                    const body = document.getElementById('clause-' + from)?.querySelector('.clause-text');
                    const link = [...body.querySelectorAll('.clause-ref')].find(n => n.textContent === 'Clause ' + item);
                    const target = [...body.querySelectorAll('p')].find(n => n.textContent.startsWith(item + ' '));
                    if (!link || !target) return false;
                    link.click();
                    const panel = body.closest('#panelMain').getBoundingClientRect();
                    const rect = target.getBoundingClientRect();
                    return rect.top >= panel.top - 2 && rect.top < panel.bottom;
                }, { from, item });
                continue;
            }
            await page.waitForFunction(({ from, to, contract }) => {
                const body = document.getElementById('clause-' + from)?.querySelector('.clause-text');
                const link = Array.from(body?.querySelectorAll('.clause-ref') || []).find(n =>
                    n.dataset.targetContract === contract && n.dataset.targetClause === to);
                if (!link) return false;
                link.click();
                return true;
            }, { from, to, contract });
            assert.deepEqual(await page.evaluate(() => [currentRefId,
                isViewingCrossContractRef ? crossRefContractKey : activeContractKey]), [to, contract]);
        }
        await page.getByRole('button', { name: '打开条款关系图' }).click();
        await page.locator('#clauseGraphDialog[open] #cgSearch').fill(key);
        await page.locator('#cgDetails h3').filter({ hasText: '搜索结果' }).waitFor();
        const more = page.locator('#cgDetails .cg-pager');
        for (let i = 0; i < ids.length && await more.count(); ++i) await more.click();
        const labels = page.locator('#cgDetails .cg-row > span:first-child');
        const actual = await labels.allTextContents();
        assert.equal(actual.length, ids.length, 'graph entry count');
        const wanted = rows ? ids.map(id => rows[id].graphTitle) : [];
        if (rows) {
            assert.ok(wanted.every(v => typeof v === 'string' && v.trim()), 'provide graphTitle per entry');
            assert.deepEqual([...actual].sort(), [...wanted].sort(), 'graph titles');
        }
        await labels.first().click();
        await page.waitForFunction(label => document.querySelector('#cgDetails h3')?.textContent === label, actual[0]);
        assert.deepEqual(errors, [], 'The application reported page errors');
        console.log(JSON.stringify({ imported: ids.length, fields_checked: true, rendered_entries_checked: ids.length,
            bookmarks_checked: bookmarks.length, links_checked: links.length, graph_count: actual.length,
            graph_titles_checked: wanted.length, shortName: key }));
    } finally {
        try {
            if (browser) await browser.close();
        } finally {
            server.close();
        }
    }
}

const [, , appRoot, file, ...args] = process.argv;
const options = {};
while (args.length) {
    const option = args.shift();
    if (!['--short', '--name', '--manifest', '--related'].includes(option) || !args[0]) {
        throw new Error('Invalid argument: ' + option);
    }
    options[option.slice(2)] = args.shift();
}
if (!appRoot || !file) {
    console.error('Usage: node verify_import.cjs <app-root> <contract.txt> [--short GCC] [--name name] [--manifest file] [--related file]');
    process.exitCode = 1;
} else {
    verify(path.resolve(appRoot), path.resolve(file), options).catch(error => {
        console.error(error);
        process.exitCode = 1;
    });
}
