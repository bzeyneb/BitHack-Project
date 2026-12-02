
import { useEffect, useState } from 'react'

function App() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetch('https://bithack-backend-o6py.onrender.com/api/')
      .then(response => {
        if (!response.ok) {
          throw new Error('API request failed')
        }
        return response.json()
      })
      .then(result => setData(result))
      .catch(err => setError(err.message))
  }, [])

  return (
    <div>
      <h1>BitHack 2.0</h1>

      {data && <p>{data.message}</p>}
      {error && <p>Error: {error}</p>}
      {!data && !error && <p>Connecting to backend...</p>}
    </div>
  )
}

export default App
