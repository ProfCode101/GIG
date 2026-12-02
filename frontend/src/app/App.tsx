
import { useState } from 'react'

function Line({ title, description, number }) {
  return (
    <div className="flex items-start gap-4 p-4 bg-white rounded-xl border border-gray-200 hover:border-blue-300 hover:shadow-md transition">
      <div className="w-10 h-10 flex items-center justify-center rounded-lg bg-blue-100 text-blue-600 font-bold">
        {number}
      </div>

      <div>
        <h3 className="font-semibold text-gray-800">{title}</h3>
        <p className="text-sm text-gray-500 mt-1">{description}</p>
      </div>
    </div>
  )
}

function App() {
  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">

      <div className="max-w-2xl w-full">

        {/* Header */}
        <div className="mb-8">
          <span className="text-sm font-semibold text-blue-600 uppercase tracking-wider">
            React Components
          </span>

          <h1 className="text-4xl font-bold text-gray-900 mt-2">
            Learn Once, Build Anywhere.
          </h1>

          <p className="text-gray-500 mt-3">
            Components help you break your UI into small, reusable pieces.
          </p>
        </div>

        {/* Component Cards */}
        <div className="space-y-4">
          <Line
            number="01"
            title="Reusable Components"
            description="Write once and use the same component multiple times."
          />

          <Line
            number="02"
            title="Clean Code"
            description="Keep your application organized and easy to maintain."
          />

          <Line
            number="03"
            title="Flexible Design"
            description="Pass props to customize each component."
          />
        </div>

        {/* Footer */}
        <div className="mt-8 p-4 bg-blue-600 rounded-xl text-white">
          <p className="font-semibold">Small components, bigger possibilities.</p>
          <p className="text-sm text-blue-100 mt-1">
            Built with React and Tailwind CSS.
          </p>
        </div>

      </div>
    </div>
  )
}

export default App
