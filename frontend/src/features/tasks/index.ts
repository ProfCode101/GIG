// What the rest of the app may import from this folder.
// app/router.tsx uses these two pages for /tasks, /jobs and /tasks/:jobId, /jobs/:jobId.
//
// Data flow: page -> hooks.ts -> service.ts (builds the query) -> api.ts -> backend /worker/tasks

export { BrowseJobsPage } from './pages/BrowseJobsPage'
export { JobDetailPage } from './pages/JobDetailPage'
