import { BrowserRouter } from 'react-router'
import { AppProviders } from './AppProviders'
import { AppRoutes } from './router'
import { VerificationRedirect } from '../features/verification/components/VerificationRedirect' // [rabeya] sign-in redirect

export default function App() {
  return (
    <BrowserRouter>
      <AppProviders>
        <VerificationRedirect />
        <AppRoutes />
      </AppProviders>
    </BrowserRouter>
  )
}
