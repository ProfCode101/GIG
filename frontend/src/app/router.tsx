import { Link, Route, Routes } from 'react-router'
import { AuthPage } from '../features/auth'
import { HomePage } from '../features/home'
import { TasksPage } from '../features/tasks'
import { MainLayout } from '../shared/components/MainLayout'

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<MainLayout />}>
        <Route index element={<HomePage />} />
        <Route path="auth" element={<AuthPage />} />
        <Route path="tasks" element={<TasksPage />} />
        <Route
          path="*"
          element={
            <>
              <h1 className="text-3xl font-semibold">Page not found</h1>
              <Link className="mt-4 inline-block text-blue-700 underline" to="/">
                Back to home
              </Link>
            </>
          }
        />
      </Route>
    </Routes>
  )
}
