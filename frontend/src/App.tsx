import { Component, ErrorInfo, lazy, ReactNode, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { missingEnv } from '@/lib/env';
import { ThemeProvider } from '@/context/ThemeContext';
import { ToastProvider } from '@/context/ToastContext';
import { AuthProvider, useAuth } from '@/context/AuthContext';
import { PlatformProvider } from '@/context/PlatformContext';
import { AppShell } from '@/components/layout/AppShell';
import { Spinner } from '@/components/ui/Feedback';
import { Login } from '@/pages/auth/Login';
import { SignUp } from '@/pages/auth/SignUp';
import { ForgotPassword } from '@/pages/auth/ForgotPassword';
import { ResetPassword } from '@/pages/auth/ResetPassword';
import { SetupRequired } from '@/pages/auth/SetupRequired';
import { NotFound } from '@/pages/NotFound';

const named = <K extends string>(load: () => Promise<Record<K, React.ComponentType>>, key: K) =>
  lazy(() => load().then((m) => ({ default: m[key] })));

const Dashboard = named(() => import('@/pages/Dashboard'), 'Dashboard');
const NewAnalysis = named(() => import('@/pages/NewAnalysis'), 'NewAnalysis');
const ModuleRoute = named(() => import('@/pages/ModuleRoute'), 'ModuleRoute');
const Results = named(() => import('@/pages/Results'), 'Results');
const History = named(() => import('@/pages/History'), 'History');
const Reports = named(() => import('@/pages/Reports'), 'Reports');
const ModelPerformance = named(() => import('@/pages/ModelPerformance'), 'ModelPerformance');
const Assistant = named(() => import('@/pages/Assistant'), 'Assistant');
const Documentation = named(() => import('@/pages/Documentation'), 'Documentation');
const Settings = named(() => import('@/pages/Settings'), 'Settings');

class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(error: Error, info: ErrorInfo) { console.error('MedVision interface error', error, info); }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <main className="flex min-h-screen items-center justify-center p-6">
        <div className="panel max-w-md p-8 text-center">
          <h1 className="text-lg font-semibold">This page stopped working</h1>
          <p className="mt-2 text-sm text-muted">Reload to continue. Your saved analyses are not affected.</p>
          <button className="mt-5 rounded bg-primary px-4 py-2 text-sm font-medium text-primary-ink" onClick={() => window.location.reload()}>Reload</button>
        </div>
      </main>
    );
  }
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { session, loading, recovering } = useAuth();
  const location = useLocation();
  if (loading) return <Spinner label="Signing you in" />;
  if (!session) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (recovering) return <Navigate to="/reset-password" replace />;
  return <>{children}</>;
}

function PublicOnly({ children }: { children: ReactNode }) {
  const { session, loading } = useAuth();
  if (loading) return <Spinner />;
  return session ? <Navigate to="/dashboard" replace /> : <>{children}</>;
}

function Workspace() {
  return (
    <PlatformProvider>
      <AppShell>
        <Suspense fallback={<Spinner />}>
          <Routes>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/analyze" element={<NewAnalysis />} />
            <Route path="/modules/:key" element={<ModuleRoute />} />
            <Route path="/results/:id" element={<Results />} />
            <Route path="/history" element={<History />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/models" element={<ModelPerformance />} />
            <Route path="/assistant" element={<Assistant />} />
            <Route path="/docs" element={<Documentation />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Suspense>
      </AppShell>
    </PlatformProvider>
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider>
        {missingEnv.length ? <SetupRequired /> : (
          <ToastProvider>
            <AuthProvider>
              <BrowserRouter>
                <Routes>
                  <Route path="/login" element={<PublicOnly><Login /></PublicOnly>} />
                  <Route path="/signup" element={<PublicOnly><SignUp /></PublicOnly>} />
                  <Route path="/forgot-password" element={<PublicOnly><ForgotPassword /></PublicOnly>} />
                  <Route path="/reset-password" element={<ResetPassword />} />
                  <Route path="/*" element={<RequireAuth><Workspace /></RequireAuth>} />
                </Routes>
              </BrowserRouter>
            </AuthProvider>
          </ToastProvider>
        )}
      </ThemeProvider>
    </ErrorBoundary>
  );
}
