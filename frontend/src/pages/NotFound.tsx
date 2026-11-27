import { Link } from 'react-router-dom';

export function NotFound() {
  return (
    <div className="py-24 text-center">
      <p className="text-sm text-muted">404</p>
      <h1 className="mt-1 text-2xl font-semibold">This page doesn't exist</h1>
      <Link to="/dashboard" className="link mt-4 inline-block text-sm">Go to the dashboard</Link>
    </div>
  );
}
