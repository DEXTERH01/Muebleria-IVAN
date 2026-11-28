import { randomUUID } from 'node:crypto';
import { expect, test } from '@playwright/test';

test('registro Gmail, perfil propio, cierre de sesión y reingreso', async ({ page }) => {
  const nonce = randomUUID().replaceAll('-', '');
  const email = `cliente.registro.${nonce}@gmail.com`;
  const password = `Local-${nonce}!aA1`;
  const fullName = `Cliente Registro ${nonce.slice(0, 8)}`;

  await page.goto('/crear-cuenta');
  await page.getByLabel('Nombre completo').fill(fullName);
  await page.getByLabel('Correo Gmail').fill(email);
  await page.getByLabel(/^Contraseña/).fill(password);

  const registered = page.waitForResponse(
    (response) => response.url().endsWith('/api/v1/auth/register')
      && response.request().method() === 'POST',
  );
  await page.getByRole('button', { name: 'Crear cuenta' }).click();
  expect((await registered).status()).toBe(201);

  await expect(page).toHaveURL(/\/mi-cuenta$/);
  const profile = page.getByLabel('Perfil del cliente');
  await expect(profile).toContainText(fullName);
  await expect(profile).toContainText(email);

  await profile.getByRole('button', { name: 'Cerrar sesión' }).click();
  await expect(page).toHaveURL(/\/iniciar-sesion$/);

  await page.getByLabel('Correo electrónico').fill(email);
  await page.getByLabel(/^Contraseña/).fill(password);
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();

  await expect(page).toHaveURL(/\/mi-cuenta$/);
  await expect(page.getByLabel('Perfil del cliente')).toContainText(fullName);
});
