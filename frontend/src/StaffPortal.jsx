import { AuthProvider } from './auth/AuthContext.jsx'
import RequireStaff from './auth/RequireStaff.jsx'
import { Navigate, Route, Routes } from 'react-router-dom'
import StaffDashboard from './pages/StaffDashboard.jsx'
import StaffLoginPage from './pages/StaffLoginPage.jsx'

function StaffPortal() {
  return (
    <AuthProvider>
      <Routes>
        <Route element={<StaffLoginPage />} path="login" />
        <Route element={<RequireStaff />}>
          <Route element={<StaffDashboard />} index />
        </Route>
        <Route element={<Navigate replace to="/" />} path="*" />
      </Routes>
    </AuthProvider>
  )
}

export default StaffPortal
