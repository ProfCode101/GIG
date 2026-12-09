import { BrowserRouter } from 'react-router'
import { AppProviders } from './AppProviders'
import { AppRoutes } from './router'

export default function App() {
  return (
    <BrowserRouter>
      <AppProviders>
        <AppRoutes />
      </AppProviders>
    </BrowserRouter>
  )
}
