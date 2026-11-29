import { useState, type ReactNode } from 'react';
import { useAuth } from '../auth/AuthProvider';
import { ThemeToggle } from '../theme/ThemeProvider';
import { Button, Modal } from './ui';
import { BrandMark } from './BrandMark';
export function Logo(){return <button className="logo" onClick={()=>navigate('/')} title="Ir al inicio"><BrandMark /><span className="logo-divider" aria-hidden="true"/><span className="logo-copy"><span className="logo-wordmark">Mueblería <i>Iván</i></span><span className="logo-tagline">DISEÑO A TU MEDIDA</span></span></button>}
export const navigate=(to:string)=>{window.history.pushState({},'',to);window.dispatchEvent(new PopStateEvent('popstate'))};
export const navigateBack=()=>{if(window.history.length>1&&document.referrer.startsWith(window.location.origin))window.history.back();else navigate('/admin')};
export function Navbar(){
  const auth=useAuth();
  const [menuOpen,setMenuOpen]=useState(false);
  const isStaff=auth?.profile?.role==='admin'||auth?.profile?.role==='operator';
  const accountPath=!auth?.session?'/iniciar-sesion':isStaff?'/admin':'/mi-cuenta';
  const accountLabel=!auth?.session?'Iniciar sesión':isStaff?'Panel administrativo':'Mi cuenta';
  const handleLink=(event:React.MouseEvent<HTMLAnchorElement>)=>{go(event);setMenuOpen(false)};

  return <div className="navbar-wrap"><header className="navbar"><Logo/><button className="menu-toggle" type="button" aria-label={menuOpen?'Cerrar menú':'Abrir menú'} aria-expanded={menuOpen} onClick={()=>setMenuOpen(value=>!value)}><span/><span/></button><nav className={menuOpen?'primary-nav is-open':'primary-nav'} aria-label="Navegación principal"><a href="/" onClick={handleLink}>Inicio</a><a href="/catalogo" onClick={handleLink}>Catálogo</a><a href="/#como-funciona" onClick={handleLink}>¿Cómo trabajamos?</a><div className="nav-mobile-actions"><ThemeToggle className="theme-toggle theme-toggle-mobile"/><button onClick={()=>navigate(accountPath)}>{accountLabel}</button><Button onClick={()=>navigate('/cotizador')}>Cotizar proyecto</Button></div></nav><div className="nav-actions"><ThemeToggle/><button className="view-switch" onClick={()=>navigate(accountPath)}>{accountLabel}</button><Button onClick={()=>navigate('/cotizador')}>Cotizar proyecto</Button></div></header></div>
}
function go(e:React.MouseEvent<HTMLAnchorElement>){e.preventDefault();const href=e.currentTarget.getAttribute('href')??'/';navigate(href);const hash=new URL(href,window.location.origin).hash;if(hash)window.requestAnimationFrame(()=>document.getElementById(decodeURIComponent(hash.slice(1)))?.scrollIntoView({behavior:'smooth'}));else window.requestAnimationFrame(()=>window.scrollTo({top:0,behavior:'smooth'}))}
export function Footer(){return <footer className="footer"><div><div className="footer-logo">Mueblería <i>Iván</i></div><p>Diseñamos muebles que hacen hogar.</p></div><p>Lima, Perú · Atención personalizada</p><div className="footer-links"><a href="/catalogo" onClick={go}>Catálogo</a><a href="/cotizador" onClick={go}>Cotiza tu mueble</a></div></footer>}
const side: [string, string, string][] = [
  ['/admin', '▦', 'Resumen'], ['/admin/cotizaciones', '▧', 'Cotizaciones'],
  ['/admin/pedidos', '□', 'Pedidos'], ['/admin/kanban', '▤', 'Producción'],
  ['/admin/pagos', '◉', 'Pagos'], ['/admin/clientes', '♙', 'Clientes'],
  ['/admin/catalogo', '◇', 'Catálogo'], ['/admin/analitica', '✦', 'Análisis IA'],
  ['/admin/optimizaciones', '↗', 'Optimizaciones'], ['/admin/equipo', '♧', 'Equipo'],
  ['/admin/ingresos', '◔', 'Ingresos'],
];

export function AdminLayout({ children, title, subtitle }: { children: ReactNode; title: string; subtitle: string }) {
  const current = window.location.pathname;
  const auth = useAuth();
  const isAdmin = auth?.profile?.role === 'admin';
  const [manualOpen, setManualOpen] = useState(false);
  const roleLabel = isAdmin ? 'Administrador' : 'Operador';
  const displayName = auth?.profile?.fullName || 'Equipo Mueblería Iván';
  const initials = displayName.split(' ').slice(0, 2).map((part) => part[0]).join('').toUpperCase();
  const visibleSide = side.filter(([href]) => (
    !['/admin/equipo', '/admin/ingresos', '/admin/catalogo', '/admin/cotizaciones'].includes(href)
    || isAdmin
  ));
  const signOut = async () => {
    try {
      await auth?.signOut();
      navigate('/iniciar-sesion');
    } catch {
      window.alert('No se pudo cerrar la sesión. Inténtalo de nuevo.');
    }
  };

  return (
    <div className="admin-shell">
      <aside className="sidebar">
        <Logo />
        <p className="sidebar-caption">PANEL ADMINISTRATIVO</p>
        <nav aria-label="Navegación administrativa">
          {visibleSide.map(([href, icon, label]) => (
            <a key={href} href={href} onClick={go} className={current === href ? 'active' : ''} aria-label={label} title={label}>
              <span aria-hidden="true">{icon}</span>{label}
            </a>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <button onClick={navigateBack} className="back-client">← Volver atrás</button>
          <button onClick={() => void signOut()} className="back-client">Cerrar sesión</button>
          <small>Mueblería Iván<br />Lima, Perú</small>
        </div>
      </aside>
      <main className="admin-main">
        <header className="admin-header">
          <div><p>{subtitle}</p><h1>{title}</h1></div>
          <div className="admin-header-actions">
            {isAdmin && (
              <Button variant="secondary" className="admin-manual-button" onClick={() => setManualOpen(true)}>
                Manual
              </Button>
            )}
            <ThemeToggle />
            <div className="admin-user">
              <span aria-hidden="true">{initials}</span>
              <div><b>{displayName}</b><small>{roleLabel}</small></div>
            </div>
          </div>
        </header>
        {children}
      </main>
      {isAdmin && (
        <Modal open={manualOpen} onClose={() => setManualOpen(false)} title="Manual rápido del administrador">
          <div className="admin-manual-content">
            <p>Usa tu cuenta individual y revisa estas tareas desde el menú lateral.</p>
            <section>
              <h3>Cotizaciones y taller</h3>
              <ul>
                <li>Revisa cada cotización; aprobarla no crea el pedido. Usa <b>Convertir en pedido</b> cuando esté acordado.</li>
                <li>Actualiza la etapa de producción conforme avanza el trabajo. Confirma el anticipo antes de iniciar y el saldo antes de entregar.</li>
                <li>Registra pagos con fecha y medio correctos. Corrige movimientos mediante reversión; no se borran.</li>
              </ul>
            </section>
            <section>
              <h3>Control del negocio</h3>
              <ul>
                <li>En <b>Ingresos</b> elige periodo y fecha de corte. Registra solo gastos pagados; el resultado neto no es utilidad contable.</li>
                <li>En <b>Clientes</b> consulta historial y saldos. En <b>Catálogo</b> agrega imágenes y su descripción accesible.</li>
              </ul>
            </section>
            <section>
              <h3>Decisiones y accesos</h3>
              <ul>
                <li><b>Análisis IA</b> y <b>Optimizaciones</b> ofrecen referencias; no cambian pedidos ni pagos automáticamente. Verifica si los resultados dicen “Datos de prueba”.</li>
                <li>En <b>Equipo</b> invita personal y administra roles. Mantén al menos un administrador activo y no compartas tu contraseña.</li>
              </ul>
            </section>
          </div>
        </Modal>
      )}
    </div>
  );
}
