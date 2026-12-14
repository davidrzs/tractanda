import { test, expect } from '@playwright/test';

test('coverage counts, hatching, map captions and empty commune pages', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/de');
  // Hinwil and Wetzikon have files; the hatching is the register's blocked_robots
  await expect(page.locator('.coverage-count strong')).toHaveText('2');
  const empty = page.locator('.atlas-map a[href="/de/gemeinden/1"]');
  await expect(empty.locator('path[fill^="url"]')).toHaveCount(1);
  await expect(
    page.locator('.atlas-map a[href="/de/gemeinden/121"] path[fill^="url"]')
  ).toHaveCount(1);
  await expect(page.locator('.atlas-map a[href="/de/gemeinden/2"] path[fill^="url"]')).toHaveCount(
    0
  );
  await expect(page.locator('.atlas-map a[href="/de/gemeinden/3"] path[fill^="url"]')).toHaveCount(
    0
  );
  // the map is outside the tab order: the finder and the list reach the communes by keyboard
  await expect(empty).toHaveAttribute('tabindex', '-1');
  await empty.hover();
  await expect(page.locator('.map-caption')).toContainText('Sammlung teilweise eingeschränkt');
  await page.screenshot({ path: 'test-results/access-home-desktop.png', fullPage: true });
  await empty.click();
  await expect(page.locator('h1')).toHaveText('Aeugst am Albis');
  await expect(page.locator('.access-notice')).toContainText('robots.txt');
  await expect(page.locator('.access-notice a').last()).toHaveAttribute(
    'href',
    'https://commune.example/robots.txt'
  );
  // the checked date appears once, never duplicated inside a nested disclosure
  const noticeText = (await page.locator('.access-notice').textContent()) ?? '';
  expect(noticeText.match(/Zuletzt geprüft/g)?.length).toBe(1);
  await expect(page.locator('.empty-state')).toContainText('noch keine Dokumente');
  await page.getByRole('link', { name: 'FR', exact: true }).click();
  await expect(page.locator('.access-notice')).toContainText('collecte automatique');
  await page.getByRole('link', { name: 'IT', exact: true }).click();
  await expect(page.locator('.access-notice')).toContainText('raccolta automatica');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: 'test-results/access-commune-mobile.png', fullPage: true });
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    .toBeTruthy();
  await page.goto('/de/gemeinden/2');
  await expect(page.locator('.access-notice')).toContainText('begrenzt zurzeit die Anfragen');
  await page.goto('/de/gemeinden/3');
  await expect(page.locator('.access-notice')).toContainText('älter als sieben Tage');
  // a commune with documents does not display transient crawler errors as a warning box
  await page.goto('/de/gemeinden/117');
  await expect(page.locator('.status-line')).toContainText('Wird gesammelt');
  await expect(page.locator('.access-notice')).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('about page keeps language, explains limits and offers email contact', async ({ page }) => {
  await page.goto('/de/ueber-uns');
  await expect(page.locator('h1')).toHaveText('Über Tractanda');
  await expect(page.locator('.about-page')).toContainText(
    'ein Projekt von David Zollikofer und Elliott Ash am AI & Economics Lab der ETH Zürich'
  );
  await expect(page.locator('.about-page a[href="https://elliottash.com/"]')).toHaveText(
    'Elliott Ash'
  );
  await expect(page.locator('.about-page .eth-logo img')).toHaveAttribute('alt', 'ETH Zürich');
  await expect(page.locator('#klassifikation')).toContainText(
    'Wie die Dokumente eingeordnet werden'
  );
  await expect(page.locator('#run-classify-65e415a748e2')).toContainText('at most 150 pages');
  await expect(page.locator('#run-classify-65e415a748e2 .run-meta')).toHaveText(
    'Modell: model-x · 25 Dokumente'
  );
  // the versions: the current one's counts, the chart, and each version's changes, newest first
  const versions = page.locator('#versionen');
  await expect(versions).toContainText('Aktuelle Version: 2026.11.26');
  await expect(versions.locator('.current div').filter({ hasText: 'Texterkennung' })).toContainText(
    /1.234/ // the browser's de-CH separator
  );
  await expect(versions.locator('svg[role="img"]')).toBeVisible();
  await expect(versions.locator('.releases li')).toHaveText([
    /\+5 Dokumente · \+50 Seiten · \+1.234 im Volltext durchsuchbare Seiten · \+1.234 Seiten aus Texterkennung/,
    /Erste erfasste Version/
  ]);
  const contact = page.locator('.about-page [data-report-email]');
  await expect(contact).toHaveAttribute('href', '#report');
  await page.evaluate(() =>
    document.addEventListener('click', (event) => {
      if ((event.target as Element).closest('[data-report-email]')) event.preventDefault();
    })
  );
  await contact.click();
  await expect(contact).toHaveAttribute('href', /^mailto:.*subject=Tractanda/);
  await expect(page.locator('.about-page .report-address')).toBeVisible();
  for (const language of ['FR', 'IT']) {
    await page.getByRole('link', { name: language, exact: true }).click();
    await expect(page).toHaveURL(new RegExp(`/${language.toLowerCase()}/ueber-uns$`));
    await expect(page.locator('.about-page')).toContainText('David Zollikofer');
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    .toBeTruthy();
  await page.screenshot({ path: 'test-results/about-mobile.png', fullPage: true });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/de/ueber-uns');
  await page.screenshot({ path: 'test-results/about-desktop.png', fullPage: true });
});

test('the commune finder ignores accents, umlaut spellings and punctuation', async ({ page }) => {
  await page.goto('/de');
  await page.getByLabel('Gemeinde finden').fill('Äugst am');
  await expect(page.locator('.commune-search [role="option"]')).toHaveText([/Aeugst am Albis/]);
});

test('the start page’s search field suggests communes, and Enter still searches', async ({
  page
}) => {
  await page.goto('/de');
  const box = page.getByLabel('Ihre Gemeinde, ein Stichwort oder eine Frage');
  const options = page.locator('form .suggestions [role="option"]');
  // the canton behind the name counts
  await box.fill('aeugst am albis zh');
  await expect(options).toHaveText([/Aeugst am Albis/]);
  // a keyword that is no commune suggests nothing and says nothing
  await box.fill('Steuerfuss');
  await expect(options).toHaveCount(0);
  await expect(page.getByText('Keine Gemeinde im Archiv gefunden.')).toHaveCount(0);
  // Enter searches the documents; the results lead to the commune of that name
  await box.fill('Wetzikon');
  await expect(options).toHaveText([/Wetzikon/]);
  await box.press('Enter');
  await expect(page).toHaveURL(/\/de\/suche\?q=Wetzikon$/);
  const named = page.locator('.named-communes a');
  await expect(named).toHaveText([/Gemeinde\s+Wetzikon ZH/]);
  await named.click();
  await expect(page).toHaveURL(/\/de\/gemeinden\/121$/);
  // the menu leads to the finder; there a suggestion chosen with the arrow keys opens its page
  await page.getByRole('link', { name: 'Gemeinden', exact: true }).first().click();
  await expect(page).toHaveURL(/\/de#gemeinden$/);
  await expect(page.getByLabel('Gemeinde finden')).toBeInViewport();
  await box.fill('Wetzi');
  await box.press('ArrowDown');
  await box.press('Enter');
  await expect(page).toHaveURL(/\/de\/gemeinden\/121$/);
});

test('the status line follows what the crawler saw last', async ({ page }) => {
  // Affoltern is configured in the register, but its last check met rate limiting
  await page.goto('/de/gemeinden/2');
  await expect(page.locator('.status-line')).toContainText('Sammeln vorübergehend gestört');
  await expect(page.locator('.status-line')).not.toContainText('Wird gesammelt');
  // the register's blocked statuses concern the minutes, not the whole website
  await page.goto('/de/gemeinden/4');
  await expect(page.locator('.status-line')).toContainText(
    'Protokolle durch robots.txt ausgeschlossen'
  );
});

test('communes without financial figures hide the tab and redirect direct links', async ({
  page
}) => {
  await page.goto('/fr/gemeinden/1/finanzen');
  await expect(page).toHaveURL(/\/fr\/gemeinden\/1$/);
  await expect(page.locator('a[href$="/finanzen"]')).toHaveCount(0);
});

test('the English start page shows the English film, other languages the German one', async ({
  page
}) => {
  await page.goto('/de');
  await expect(page.locator('.film video')).toHaveAttribute('src', '/film/tractanda-de.mp4');
  await expect(page.locator('.film video')).toHaveAttribute(
    'poster',
    '/film/tractanda-de-poster.jpg'
  );
  await page.getByRole('link', { name: 'EN', exact: true }).click();
  await expect(page).toHaveURL(/\/en$/);
  await expect(page.locator('.film video')).toHaveAttribute('src', '/film/tractanda-en.mp4');
  await expect(page.locator('.film video')).toHaveAttribute(
    'poster',
    '/film/tractanda-en-poster.jpg'
  );
  await page.getByRole('link', { name: 'FR', exact: true }).click();
  await expect(page).toHaveURL(/\/fr$/);
  await expect(page.locator('.film video')).toHaveAttribute('src', '/film/tractanda-de.mp4');
});
