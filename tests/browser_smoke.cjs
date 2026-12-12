const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.RESTAURANT_BROWSER || undefined,
    args: ['--no-sandbox'],
  });
  try {
    const page = await browser.newPage({viewport:{width:1440,height:1024},acceptDownloads:true});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const url = process.env.RESTAURANT_URL || 'http://127.0.0.1:8000';
    if (process.env.RESTAURANT_TEST_BRIDGE) await require(process.env.RESTAURANT_TEST_BRIDGE).route(page);
    const initial = page.waitForResponse(r => r.url().endsWith('/api/run') && r.request().method()==='POST');
    await Promise.all([page.goto(url), initial]);
    const outcome = await (await initial).json();
    assert.ok(outcome.metrics.completed > 0);
    await page.getByText('Operating day',{exact:true}).waitFor();
    if (process.env.RESTAURANT_SCREENSHOT) await page.screenshot({path: process.env.RESTAURANT_SCREENSHOT});

    await page.getByRole('link',{name:'Live simulation',exact:true}).click();
    await page.locator('#step').click();
    const before = await page.locator('#run-clock').textContent();
    await page.locator('#resume').click();
    await page.locator('#pause').click();
    const paused = await page.locator('#run-clock').textContent();
    await page.waitForTimeout(200);
    assert.equal(await page.locator('#run-clock').textContent(),paused);
    await page.locator('#resume').click();
    await page.waitForFunction(value => document.querySelector('#run-clock').textContent !== value,paused);
    await page.locator('#stop').click();
    await page.locator('#reset').click();
    assert.equal(await page.locator('#run-clock').textContent(),before);
    await page.locator('#log-filter select[name=type]').selectOption('finance');
    await page.getByRole('button',{name:'Filter',exact:true}).click();
    assert.ok((await page.locator('#log-count').textContent()).endsWith(String(outcome.metrics.completed)));

    await page.getByRole('link',{name:'Configuration',exact:true}).click();
    await page.locator('[name=preset]').selectOption('preset:Basic Restaurant');
    await page.getByRole('button',{name:'Load selected'}).click();
    const name = 'Browser test '+Date.now();
    await page.locator('[name=name]').fill(name);
    await page.getByRole('button',{name:'Save new'}).click();
    await page.locator('[name=preset] option').filter({hasText:name+' (saved)'}).waitFor({state:'attached'});

    await page.getByRole('link',{name:'Queuing analysis',exact:true}).click();
    await page.getByRole('button',{name:'Run benchmark'}).click();
    await page.getByRole('columnheader',{name:'Theory',exact:true}).waitFor();
    for(const name of ['Kitchen management','Dine-in analysis','Delivery management','Inventory simulation','Financial analysis']){
      await page.getByRole('link',{name,exact:true}).click();
      await page.getByRole('heading',{name,exact:true}).waitFor();
    }
    assert.equal(await page.getByRole('link',{name:'Scenario comparison'}).count(),0);
    await page.getByRole('link',{name:'Queuing analysis'}).click();
    assert.equal(await page.locator('#cashier-table tbody tr').count(),25);
    await page.locator('#cashier-table [data-next]').click();
    assert.match(await page.locator('#cashier-table [data-row-count]').textContent(),/^26/);
    await page.getByRole('link',{name:'Inventory simulation'}).click();
    await page.getByLabel('Ingredient').selectOption('Bread');
    await page.getByRole('heading',{name:'Inventory simulation table · Bread'}).waitFor();
    assert.ok(await page.locator('#inventory-table tbody tr').count()>0);
    await page.getByRole('link',{name:'Reports & documentation',exact:true}).click();
    for(const [name,signature] of [['Results CSV','measure,value'],['Financial workbook','PK'],['Simulation report PDF','%PDF']]){
      const next = page.waitForEvent('download');
      await page.getByRole('button',{name,exact:true}).click();
      const file = await (await next).path();
      assert.ok((await fs.readFile(file)).subarray(0,64).toString().includes(signature));
    }
    await page.getByRole('button',{name:'Toggle color theme'}).click();
    assert.equal(await page.locator('html').getAttribute('data-theme'),'dark');
    await page.setViewportSize({width:390,height:844});
    await page.getByRole('button',{name:'Toggle navigation'}).click();
    await page.getByRole('link',{name:'Overview',exact:true}).click();
    await page.getByRole('heading',{name:'Operations overview',exact:true}).waitFor();
    await page.waitForFunction(()=>document.querySelector('#menu').getAttribute('aria-expanded')==='false');
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
    assert.deepEqual(errors,[]);
    console.log('Browser smoke test passed across all 10 pages, playback, configuration, simulation tables and exports.');
  } finally {
    await browser.close();
  }
})().catch(error=>{ console.error(error); process.exitCode=1; });

