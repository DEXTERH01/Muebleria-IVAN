import type { ApiOrderDetail } from '../../api/modules/orders';

export function OrderProjectPanel({ order }: { order: ApiOrderDetail }) {
  const address = order.deliveryAddress;
  return <section className="admin-card order-project-panel" aria-label="Proyecto y entrega">
    <h2>Proyecto y entrega</h2>
    {(order.items ?? []).length === 0 ? <p>No hay artículos disponibles para este pedido.</p> : (
      <ul className="order-project-items">
        {order.items.map((item) => <li key={item.id}>
          <h3>{item.productName}</h3>
          <dl className="info-list">
            <div><dt>Cantidad</dt><dd>{item.quantity}</dd></div>
            <div><dt>Dimensiones</dt><dd>{item.widthMm / 10} × {item.heightMm / 10} × {item.depthMm / 10} cm</dd></div>
            <div><dt>Material</dt><dd>{item.materialName || 'Sin material especificado'}</dd></div>
            <div><dt>Acabado</dt><dd>{item.finishName || 'Sin acabado especificado'}</dd></div>
            <div><dt>Accesorios</dt><dd>{item.accessoryNames.join(', ') || 'Sin accesorios'}</dd></div>
          </dl>
        </li>)}
      </ul>
    )}
    <h3>Dirección de entrega</h3>
    {address ? <>
      <p>{address.address} · {address.district}</p>
      {address.reference && <p>Referencia: {address.reference}</p>}
    </> : <p>Sin dirección de entrega disponible.</p>}
  </section>;
}
