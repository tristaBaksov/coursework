import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import { Spinner } from './components/ui'
import { useAuth } from './hooks/useAuth'
import { AuthStart, SignIn, SignUp } from './pages/AuthPages'
import Dashboard from './pages/Dashboard'
import Projects from './pages/Projects'
import Hosts from './pages/Hosts'
import HostCard from './pages/HostCard'
import HostFormPage from './pages/HostFormPage'
import Statuses from './pages/Statuses'
import Checks from './pages/Checks'
import { IncidentDetail, Incidents } from './pages/Incidents'
import Notifications from './pages/Notifications'
import Requests from './pages/Requests'
import Users from './pages/Users'
import Audit from './pages/Audit'
import Reports from './pages/Reports'
import Account from './pages/Account'
import { ErrorPage } from './pages/ErrorPage'

function Protected({ children }) {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <Spinner />
  if (!user) return <Navigate to="/start" replace state={{ from: location.pathname }} />
  return children
}

function RoleGate({ roles, children }) {
  const { can } = useAuth()
  return can(...roles) ? children : <ErrorPage code={403} />
}

function Public({ children }) {
  const { user, loading } = useAuth()
  if (loading) return <Spinner />
  return user ? <Navigate to="/" replace /> : children
}

export default function App() {
  return (
    <Routes>
      <Route path="/start" element={<Public><AuthStart /></Public>} />
      <Route path="/signin" element={<Public><SignIn /></Public>} />
      <Route path="/signup" element={<Public><SignUp /></Public>} />
      <Route path="/401" element={<ErrorPage code={401} />} />
      <Route element={<Protected><Layout /></Protected>}>
        <Route index element={<Dashboard />} />
        <Route path="projects" element={<Projects />} />
        <Route path="hosts" element={<Hosts />} />
        <Route path="hosts/new" element={<RoleGate roles={['admin', 'devops']}><HostFormPage /></RoleGate>} />
        <Route path="hosts/:id" element={<HostCard />} />
        <Route path="hosts/:id/edit" element={<RoleGate roles={['admin', 'devops']}><HostFormPage /></RoleGate>} />
        <Route path="statuses" element={<Statuses />} />
        <Route path="checks" element={<Checks />} />
        <Route path="incidents" element={<Incidents />} />
        <Route path="incidents/:id" element={<IncidentDetail />} />
        <Route path="notifications" element={<Notifications />} />
        <Route path="reports" element={<Reports />} />
        <Route path="requests" element={<RoleGate roles={['admin', 'support']}><Requests /></RoleGate>} />
        <Route path="users" element={<RoleGate roles={['admin']}><Users /></RoleGate>} />
        <Route path="audit" element={<RoleGate roles={['admin']}><Audit /></RoleGate>} />
        <Route path="account" element={<Account />} />
        <Route path="*" element={<ErrorPage code={404} />} />
      </Route>
    </Routes>
  )
}
