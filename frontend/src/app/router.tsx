import { Link, Route, Routes } from 'react-router'
import { AuthPage } from '../features/auth'
import { HomePage } from '../features/home'
import { TasksPage } from '../features/tasks'
import {
  EmailVerificationPage,
  FaceCheckPage,
  NationalIdRoutes,
  NationalIdUploadPage,
  NationalIdReviewPage,
  VerificationStatusPage,
} from '../features/verification'
import { MainLayout } from '../shared/components/MainLayout'

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<MainLayout />}>
        <Route index element={<HomePage />} />
        <Route path="auth" element={<AuthPage />} />
        <Route path="tasks" element={<TasksPage />} />
        <Route path="verification">
          <Route index element={<EmailVerificationPage />} />
          <Route element={<NationalIdRoutes />}>
            <Route path="national-id" element={<NationalIdUploadPage />} />
            <Route path="national-id/review" element={<NationalIdReviewPage />} />
            <Route path="face-check" element={<FaceCheckPage />} />
            <Route path="status" element={<VerificationStatusPage status="pending" />} />
            <Route path="status/verified" element={<VerificationStatusPage status="verified" />} />
          </Route>
        </Route>
        <Route
          path="*"
          element={
            <>
              <h1 className="text-3xl font-semibold">Page not found</h1>
              <Link className="mt-4 inline-block text-[#12684f] underline" to="/">
                Back to home
              </Link>
            </>
          }
        />
      </Route>
    </Routes>
  )
}
