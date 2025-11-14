import { useQuery } from 'react-query'
import { History, Music } from 'lucide-react'
import { recommendationAPI } from '../services/api'

export default function HistoryPage() {
  const { data: history, isLoading } = useQuery('recommendationHistory', () =>
    recommendationAPI.getHistory().then((res) => res.data)
  )

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="text-center">
          <Music className="h-12 w-12 text-primary-600 mx-auto animate-pulse" />
          <p className="mt-4 text-gray-600 dark:text-gray-300">Loading history...</p>
        </div>
      </div>
    )
  }

  if (!history || history.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-4">
        <History className="h-24 w-24 text-gray-400" />
        <h2 className="text-2xl font-semibold text-gray-600 dark:text-gray-300">
          No History Yet
        </h2>
        <p className="text-gray-500 dark:text-gray-400">
          Upload a photo to get your first song suggestions!
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-8">
      <h1 className="text-3xl font-bold flex items-center">
        <History className="h-8 w-8 mr-3 text-primary-600" />
        Recommendation History
      </h1>

      <div className="space-y-6">
        {history.map((item, index) => (
          <div key={index} className="card">
            <div className="flex items-start justify-between mb-4">
              <div>
                <h3 className="text-lg font-semibold">Image #{item.image_id}</h3>
                <p className="text-sm text-gray-600 dark:text-gray-400">
                  {new Date(item.generated_at).toLocaleString()}
                </p>
                <span className="text-xs px-2 py-1 rounded-full bg-purple-100 dark:bg-purple-900 text-purple-700 dark:text-purple-300 mt-2 inline-block">
                  {item.model_type === 'ml' ? 'ML Ranked' : 'Heuristic'}
                </span>
              </div>
            </div>

            <div className="space-y-3">
              {item.recommendations.slice(0, 3).map((track) => (
                <div
                  key={track.id}
                  className="flex items-center justify-between p-3 bg-gray-50 dark:bg-gray-700 rounded-lg"
                >
                  <div className="flex-1 min-w-0">
                    <p className="font-medium truncate">{track.track_name}</p>
                    <p className="text-sm text-gray-600 dark:text-gray-400 truncate">
                      {track.artist_name}
                    </p>
                  </div>
                  <div className="flex items-center space-x-2 ml-4">
                    <span className="text-xs px-2 py-1 rounded bg-primary-100 dark:bg-primary-900 text-primary-700 dark:text-primary-300">
                      #{track.rank}
                    </span>
                    <a
                      href={track.spotify_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-sm text-primary-600 hover:text-primary-700"
                    >
                      Open
                    </a>
                  </div>
                </div>
              ))}
              {item.recommendations.length > 3 && (
                <p className="text-sm text-gray-500 dark:text-gray-400 text-center">
                  +{item.recommendations.length - 3} more
                </p>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
