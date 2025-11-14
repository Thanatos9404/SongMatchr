import { useState } from 'react'
import { useQuery, useMutation } from 'react-query'
import { Upload, Music, Sparkles, CheckCircle, XCircle } from 'lucide-react'
import { useDropzone } from 'react-dropzone'
import toast from 'react-hot-toast'
import useAuthStore from '../stores/authStore'
import { authAPI, userAPI, imageAPI, recommendationAPI } from '../services/api'
import TrackCard from '../components/TrackCard'

export default function HomePage() {
  const { token, setAuth } = useAuthStore()
  const [uploadedImage, setUploadedImage] = useState(null)
  const [imageAnalysis, setImageAnalysis] = useState(null)
  const [recommendations, setRecommendations] = useState(null)

  // Get user profile
  const { data: userProfile, isLoading: profileLoading } = useQuery(
    'userProfile',
    () => userAPI.getProfile().then((res) => res.data),
    { enabled: !!token }
  )

  // Upload image mutation
  const uploadMutation = useMutation(
    (file) => imageAPI.upload(file),
    {
      onSuccess: (response) => {
        setImageAnalysis(response.data.image)
        toast.success('Image analyzed successfully!')
      },
      onError: (error) => {
        toast.error(error.response?.data?.detail || 'Failed to upload image')
      },
    }
  )

  // Get recommendations mutation
  const recommendationsMutation = useMutation(
    (imageId) => recommendationAPI.getSuggestions(imageId),
    {
      onSuccess: (response) => {
        setRecommendations(response.data)
        toast.success('Got your perfect soundtrack!')
      },
      onError: (error) => {
        toast.error(error.response?.data?.detail || 'Failed to get recommendations')
      },
    }
  )

  const onDrop = (acceptedFiles) => {
    if (acceptedFiles.length > 0) {
      const file = acceptedFiles[0]
      setUploadedImage(URL.createObjectURL(file))
      uploadMutation.mutate(file)
    }
  }

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'image/*': ['.png', '.jpg', '.jpeg', '.gif', '.webp'],
    },
    maxFiles: 1,
    maxSize: 10 * 1024 * 1024, // 10MB
  })

  const handleGetSuggestions = () => {
    if (imageAnalysis?.id) {
      recommendationsMutation.mutate(imageAnalysis.id)
    }
  }

  const handleConnectSpotify = async () => {
    try {
      const response = await authAPI.getSpotifyAuthUrl()
      window.location.href = response.data.auth_url
    } catch (error) {
      toast.error('Failed to initiate Spotify authentication')
    }
  }

  if (!token) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-8 animate-fade-in">
        <div className="text-center space-y-4">
          <Music className="h-24 w-24 text-primary-600 mx-auto" />
          <h1 className="text-4xl md:text-6xl font-bold bg-gradient-to-r from-primary-600 to-purple-600 bg-clip-text text-transparent">
            Welcome to SongMatchr
          </h1>
          <p className="text-xl text-gray-600 dark:text-gray-300 max-w-2xl">
            Upload a photo and discover the perfect songs that match its mood and vibe
          </p>
        </div>

        <button
          onClick={handleConnectSpotify}
          className="btn-primary flex items-center space-x-2 px-8 py-4 text-lg"
        >
          <Music className="h-6 w-6" />
          <span>Connect with Spotify to Start</span>
        </button>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 max-w-4xl mt-12">
          <div className="card text-center">
            <Upload className="h-12 w-12 text-primary-600 mx-auto mb-4" />
            <h3 className="font-semibold text-lg mb-2">Upload a Photo</h3>
            <p className="text-gray-600 dark:text-gray-400 text-sm">
              Choose any photo that captures a moment or mood
            </p>
          </div>
          <div className="card text-center">
            <Sparkles className="h-12 w-12 text-purple-600 mx-auto mb-4" />
            <h3 className="font-semibold text-lg mb-2">AI Analysis</h3>
            <p className="text-gray-600 dark:text-gray-400 text-sm">
              Our ML model analyzes the mood, colors, and energy
            </p>
          </div>
          <div className="card text-center">
            <Music className="h-12 w-12 text-pink-600 mx-auto mb-4" />
            <h3 className="font-semibold text-lg mb-2">Get Suggestions</h3>
            <p className="text-gray-600 dark:text-gray-400 text-sm">
              Receive 5 perfectly matched songs for your photo
            </p>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-8 animate-fade-in">
      {/* Account Status */}
      {userProfile && (
        <div className="card">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-xl font-semibold mb-2">Connected Accounts</h2>
              <div className="flex items-center space-x-4">
                <div className="flex items-center space-x-2">
                  {userProfile.spotify_linked ? (
                    <CheckCircle className="h-5 w-5 text-green-500" />
                  ) : (
                    <XCircle className="h-5 w-5 text-gray-400" />
                  )}
                  <span className="text-sm">Spotify</span>
                </div>
                <div className="flex items-center space-x-2">
                  {userProfile.instagram_linked ? (
                    <CheckCircle className="h-5 w-5 text-green-500" />
                  ) : (
                    <XCircle className="h-5 w-5 text-gray-400" />
                  )}
                  <span className="text-sm">Instagram (Optional)</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Upload Area */}
      {!imageAnalysis && (
        <div
          {...getRootProps()}
          className={`card cursor-pointer transition-all hover:shadow-xl ${
            isDragActive ? 'border-4 border-primary-500 border-dashed' : ''
          }`}
        >
          <input {...getInputProps()} />
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <Upload className="h-16 w-16 text-primary-600 mb-4" />
            <p className="text-xl font-semibold mb-2">
              {isDragActive ? 'Drop your photo here' : 'Upload a Photo'}
            </p>
            <p className="text-gray-600 dark:text-gray-400">
              Drag and drop or click to select (Max 10MB)
            </p>
          </div>
        </div>
      )}

      {/* Image Preview & Analysis */}
      {uploadedImage && imageAnalysis && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          <div className="card">
            <h3 className="text-lg font-semibold mb-4">Your Photo</h3>
            <img
              src={uploadedImage}
              alt="Uploaded"
              className="w-full rounded-lg shadow-md"
            />
          </div>

          <div className="card">
            <h3 className="text-lg font-semibold mb-4">Image Analysis</h3>
            <div className="space-y-3">
              <div>
                <span className="font-medium">Mood:</span>{' '}
                <span className="capitalize text-primary-600">{imageAnalysis.mood}</span>
              </div>
              <div>
                <span className="font-medium">Energy:</span>{' '}
                <div className="mt-1 w-full bg-gray-200 rounded-full h-2">
                  <div
                    className="bg-primary-600 h-2 rounded-full"
                    style={{ width: `${(imageAnalysis.energy_score || 0) * 100}%` }}
                  />
                </div>
              </div>
              {imageAnalysis.objects && imageAnalysis.objects.length > 0 && (
                <div>
                  <span className="font-medium">Detected:</span>{' '}
                  <div className="flex flex-wrap gap-2 mt-2">
                    {imageAnalysis.objects.map((obj, i) => (
                      <span
                        key={i}
                        className="px-3 py-1 bg-primary-100 dark:bg-primary-900 text-primary-700 dark:text-primary-300 rounded-full text-sm"
                      >
                        {obj}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {!recommendations && (
              <button
                onClick={handleGetSuggestions}
                disabled={recommendationsMutation.isLoading}
                className="btn-primary w-full mt-6"
              >
                {recommendationsMutation.isLoading ? (
                  <span>Finding your soundtrack...</span>
                ) : (
                  <span className="flex items-center justify-center space-x-2">
                    <Sparkles className="h-5 w-5" />
                    <span>Find My Soundtrack</span>
                  </span>
                )}
              </button>
            )}
          </div>
        </div>
      )}

      {/* Recommendations */}
      {recommendations && (
        <div className="card animate-slide-up">
          <h2 className="text-2xl font-bold mb-6 flex items-center">
            <Music className="h-6 w-6 mr-2 text-primary-600" />
            Your Perfect Soundtrack
          </h2>
          <div className="space-y-4">
            {recommendations.recommendations.map((track, index) => (
              <TrackCard
                key={track.id}
                track={track}
                rank={index + 1}
              />
            ))}
          </div>

          <button
            onClick={() => {
              setUploadedImage(null)
              setImageAnalysis(null)
              setRecommendations(null)
            }}
            className="btn-secondary w-full mt-6"
          >
            Try Another Photo
          </button>
        </div>
      )}
    </div>
  )
}
