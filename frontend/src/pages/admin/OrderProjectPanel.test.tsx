import { cleanup, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';

import type { ApiOrderDetail } from '../../api/modules/orders';
import { OrderProjectPanel } from './OrderProjectPanel';

afterEach(cleanup);

describe('proyecto aprobado del pedido', () => {
  it('muestra todos los artículos, convierte milímetros a centímetros y usa la dirección capturada', () => {
    const item = {
      id: 'a', productId: null, productName: 'Mesa aprobada', quantity: 2,
      widthMm: 1205, heightMm: 800, depthMm: 450,
      materialName: 'MDF original', finishName: 'Nogal', accessoryNames: ['LED', 'Pasacables'],
    };
    render(<OrderProjectPanel order={{
      items: [item, { ...item, id: 'b', productName: 'Repisa aprobada', quantity: 1 }],
      deliveryAddress: { address: 'Av. Original 123', district: 'Miraflores', reference: 'Piso 2' },
    } as ApiOrderDetail} />);
    const items = screen.getAllByRole('listitem');
    expect(items).toHaveLength(2);
    expect(within(items[0]).getByText('120.5 × 80 × 45 cm')).toBeVisible();
    expect(within(items[0]).getByText('MDF original')).toBeVisible();
    expect(within(items[0]).getByText('LED, Pasacables')).toBeVisible();
    expect(screen.getByText('Repisa aprobada')).toBeVisible();
    expect(screen.getByText('Av. Original 123 · Miraflores')).toBeVisible();
    expect(screen.getByText('Referencia: Piso 2')).toBeVisible();
  });

  it('explica explícitamente la ausencia de datos en vez de mostrar medidas ficticias', () => {
    render(<OrderProjectPanel order={{ items: [] } as unknown as ApiOrderDetail} />);
    expect(screen.getByText('No hay artículos disponibles para este pedido.')).toBeVisible();
    expect(screen.getByText('Sin dirección de entrega disponible.')).toBeVisible();
    expect(screen.queryByText(/×/)).not.toBeInTheDocument();
  });
});
