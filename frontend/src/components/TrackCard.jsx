import { useState } from 'react'
import { ThumbsUp, ThumbsDown, ExternalLink, Copy } from 'lucide-react'
import { useMutation } from 'react-query'
import toast from 'react-hot-toast'
import { feedbackAPI } from '../services/api'

export default function TrackCard({ track, rank }) {
  const [feedback, setFeedback] = useState(null)

  const feedbackMutation = useMutation(
    (isPositive) =>
      feedbackAPI.submit({
        recommendation_id: track.id,
        is_positive: isPositive,
      }),
    {
      onSuccess: (_, isPositive) => {
        setFeedback(isPositive)
        toast.success(isPositive ? 'Thanks for the thumbs up!' : 'Thanks for the feedback!')
      },
      onError: () => {
        toast.error('Failed to submit feedback')
      },
    }
  )

  const handleCopyLink = () => {
    navigator.clipboard.writeText(track.spotify_url)
    toast.success('Spotify link copied!')
  }

  return (
    <div className="card hover:shadow-xl transition-shadow">
      <div className="flex items-start space-x-4">
        {/* Rank Badge */}
        <div className="flex-shrink-0">
          <div className="w-12 h-12 rounded-full bg-gradient-to-br from-primary-500 to-purple-600 flex items-center justify-center text-white font-bold text-lg">
            #{rank}
          </div>
        </div>

        {/* Track Info */}
        <div className="flex-1 min-w-0">
          <h3 className="font-semibold text-lg truncate">{track.track_name}</h3>
          <p className="text-gray-600 dark:text-gray-400 truncate">{track.artist_name}</p>
          {track.album_name && (
            <p className="text-sm text-gray-500 dark:text-gray-500 truncate">
              {track.album_name}
            </p>
          )}

          {/* Score & Model */}
          <div className="flex items-center space-x-3 mt-2">
            <span className="text-xs px-2 py-1 rounded-full bg-primary-100 dark:bg-primary-900 text-primary-700 dark:text-primary-300">
              Score: {(track.score * 100).toFixed(0)}%
            </span>
            <span className="text-xs px-2 py-1 rounded-full bg-purple-100 dark:bg-purple-900 text-purple-700 dark:text-purple-300">
              {track.model_type === 'ml' ? 'ML Ranked' : 'Heuristic'}
            </span>
          </div>

          {/* Explanation */}
          <p className="mt-3 text-sm text-gray-700 dark:text-gray-300 italic">
            "{track.explanation}"
          </p>

          {/* Source Signals */}
          {track.source_signals && Object.keys(track.source_signals).length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1">
              {Object.entries(track.source_signals)
                .slice(0, 3)
                .map(([key, value]) => (
                  <span
                    key={key}
                    className="text-xs px-2 py-0.5 rounded bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-400"
                    title={`${key}: ${typeof value === 'number' ? value.toFixed(2) : value}`}
                  >
                    {key.replace('_', ' ')}
                  </span>
                ))}
            </div>
          )}

          {/* Actions */}
          <div className="flex items-center space-x-2 mt-4">
            <a
              href={track.spotify_url}
              target="_blank"
              rel="noopener noreferrer"
              className="btn-primary text-sm flex items-center space-x-1"
            >
              <ExternalLink className="h-4 w-4" />
              <span>Open in Spotify</span>
            </a>

            <button
              onClick={handleCopyLink}
              className="btn-secondary text-sm flex items-center space-x-1"
            >
              <Copy className="h-4 w-4" />
              <span>Copy Link</span>
            </button>
          </div>
        </div>

        {/* Feedback Buttons */}
        <div className="flex flex-col space-y-2">
          <button
            onClick={() => feedbackMutation.mutate(true)}
            disabled={feedback !== null}
            className={`p-2 rounded-full transition-colors ${
              feedback === true
                ? 'bg-green-100 dark:bg-green-900 text-green-600'
                : 'hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-400'
            }`}
          >
            <ThumbsUp className="h-5 w-5" />
          </button>
          <button
            onClick={() => feedbackMutation.mutate(false)}
            disabled={feedback !== null}
            className={`p-2 rounded-full transition-colors ${
              feedback === false
                ? 'bg-red-100 dark:bg-red-900 text-red-600'
                : 'hover:bg-gray-100 dark:hover:bg-gray-700 text-gray-400'
            }`}
          >
            <ThumbsDown className="h-5 w-5" />
          </button>
        </div>
      </div>
    </div>
  )
}
