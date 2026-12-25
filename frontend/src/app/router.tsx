import { EscrowPage } from '../features/payments/pages/EscrowPage'
import { FundingPage } from '../features/payments/pages/FundingPage'
import { Link, Navigate, Route, Routes } from 'react-router'
import {
  AccountNotFoundPage,
  AuthPage,
  CheckInboxPage,
  ForgotPasswordPage,
  PasswordResetRoutes,
  PasswordUpdatedPage,
  RegisterPage,
  ResetCodeExpiredPage,
  SetNewPasswordPage,
  TooManyAttemptsPage,
  VerifyEmailPage,
} from '../features/auth'
import { CreateTaskPage } from '../features/client'
import { DashboardPage } from '../features/my-dashboard' // [rabeya] worker dashboard; Nahian's payment list is shown inside it
import { HomePage } from '../features/home'
import { NotificationsPage } from '../features/notifications'
import { ReviewPage } from '../features/reviews'
import { EscrowGuidePage, HelpCenterPage, TrustSafetyPage } from '../features/support'
import { ProfilePage } from '../features/profile'

import {
  EmailVerificationPage,
  FaceCheckPage,
  NationalIdRoutes,
  NationalIdUploadPage,
  NationalIdReviewPage,
  VerificationStatusPage,
} from '../features/verification'
import { MainLayout } from '../shared/components/MainLayout'
import { BrowseJobsPage, JobDetailPage } from '../features/tasks'
import { OffersPage } from '../features/offers'
// [rabeya] admin verification review
import { AdminRegisterPage, AdminRoute, AdminVerificationQueuePage, AdminVerificationReviewPage } from '../features/admin'
import { ApprovalStatusPage } from '../features/verification/pages/ApprovalStatusPage'
import { PublicProfilePage } from '../features/public-profile' // [rabeya] public profiles
import { JobApplicantsPage, MyJobsPage } from '../features/applicants' // [rabeya] view applicants and hire
import { ActivityPage, AdminMembersPage, AdminReportsPage } from '../features/safety' // [rabeya] activity, report/block, suspend

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<MainLayout fullWidth />}>
        <Route index element={<HomePage />} />
        <Route path="how-escrow-works" element={<EscrowGuidePage />} />
        <Route path="trust-and-safety" element={<TrustSafetyPage />} />
        <Route path="help" element={<HelpCenterPage />} />
      </Route>
      <Route element={<MainLayout />}>
        <Route path="auth">
          <Route index element={<AuthPage />} />
          <Route path="register" element={<RegisterPage />} />
          <Route path="admin-register" element={<AdminRegisterPage />} />
          <Route path="verify-email" element={<VerifyEmailPage />} />
          <Route path="forgot-password" element={<PasswordResetRoutes />}>
            <Route index element={<ForgotPasswordPage />} />
            <Route path="verify" element={<CheckInboxPage />} />
            <Route path="new-password" element={<SetNewPasswordPage />} />
            <Route path="done" element={<PasswordUpdatedPage />} />
            <Route path="expired" element={<ResetCodeExpiredPage />} />
            <Route path="too-many-attempts" element={<TooManyAttemptsPage />} />
            <Route path="not-found" element={<AccountNotFoundPage />} />
          </Route>
        </Route>
        <Route path="jobs" element={<BrowseJobsPage />} />
        <Route path="jobs/:jobId" element={<JobDetailPage />} />
        <Route path="tasks" element={<BrowseJobsPage />} />
        <Route path="tasks/:jobId" element={<JobDetailPage />} />
        <Route path="offers" element={<OffersPage />} />
        <Route path="tasks/new" element={<CreateTaskPage />} />
        <Route path="client/tasks/new" element={<Navigate to="/tasks/new" replace />} />
        <Route path="payments/jobs/:jobId/escrow" element={<EscrowPage />} />
        <Route path="payments/jobs/:jobId" element={<FundingPage />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="profiles/:userId" element={<PublicProfilePage />} />
        <Route path="client/jobs" element={<MyJobsPage />} />
        <Route path="client/jobs/:jobId/applicants" element={<JobApplicantsPage />} />
        <Route path="activity" element={<ActivityPage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="reviews/:jobId" element={<ReviewPage />} />
        <Route path="admin" element={<AdminRoute />}>
          <Route index element={<Navigate to="/admin/verifications" replace />} />
          <Route path="verifications" element={<AdminVerificationQueuePage />} />
          <Route path="verifications/:userId" element={<AdminVerificationReviewPage />} />
          <Route path="reports" element={<AdminReportsPage />} />
          <Route path="members" element={<AdminMembersPage />} />
        </Route>
        <Route path="verification">
          <Route path="approval" element={<ApprovalStatusPage />} />
          <Route element={<NationalIdRoutes />}>
            <Route index element={<EmailVerificationPage />} />
            <Route path="national-id" element={<NationalIdUploadPage />} />
            <Route path="national-id/review" element={<NationalIdReviewPage />} />
            <Route path="face-check" element={<FaceCheckPage />} />
            <Route path="status" element={<VerificationStatusPage />} />
            <Route path="status/verified" element={<Navigate to="/verification/status" replace />} />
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
