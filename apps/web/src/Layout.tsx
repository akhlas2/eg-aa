import { NavLink, Outlet } from 'react-router';

const links = [
  { to: '/', label: 'Overview' },
  { to: '/balance', label: 'Daily balance' },
  { to: '/profiles', label: 'Energy profiles' },
  { to: '/data-quality', label: 'Data quality' },
  { to: '/meter-points', label: 'Meter points' },
  { to: '/trading', label: 'Forecast & trading' },
];

export function Layout() {
  return (
    <div className="app">
      <header className="header">
        <span className="brand">eg-aa</span>
        <span className="subtitle">Energy community</span>
      </header>
      <nav className="nav">
        {links.map((link) => (
          <NavLink key={link.to} to={link.to} end={link.to === '/'}>
            {link.label}
          </NavLink>
        ))}
      </nav>
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
