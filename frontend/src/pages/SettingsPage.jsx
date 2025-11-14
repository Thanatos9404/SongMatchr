import { useState } from 'react'
import { useQuery, useMutation } from 'react-query'
import { Music, Instagram, Trash2, LogOut } from 'lucide-react'
import toast from 'react-hot-toast'
import { userAPI, authAPI } from '../services/api'
import useAuthStore from '../stores/authStore'

export default function SettingsPage() {
  const { logout } = useAuthStore()
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false)

  const { data: userProfile, refetch } = useQuery('userProfile', () =>
    userAPI.getProfile().then((res) => res.data)
  )

  const revokeSpotifyMutation = useMutation(() => authAPI.revokeSpotify(), {
    onSuccess: () => {
      toast.success('Spotify disconnected')
      refetch()
    },
    onError: () => {
      toast.error('Failed to disconnect Spotify')
    },
  })

  const revokeInstagramMutation = useMutation(() => authAPI.revokeInstagram(), {
    onSuccess: () => {
      toast.success('Instagram disconnected')
      refetch()
    },
    onError: () => {
      toast.error('Failed to disconnect Instagram')
    },
  })

  const deleteAccountMutation = useMutation(() => userAPI.deleteAccount(), {
    onSuccess: () => {
      toast.success('Account deleted successfully')
      logout()
    },
    onError: () => {
      toast.error('Failed to delete account')
    },
  })

  const handleConnectInstagram = async () => {
    try {
      const response = await authAPI.getInstagramAuthUrl()
      window.location.href = response.data.auth_url
    } catch (error) {
      toast.error('Failed to initiate Instagram authentication')
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <h1 className="text-3xl font-bold">Settings</h1>

      {/* Connected Accounts */}
      <div className="card">
        <h2 className="text-xl font-semibold mb-4">Connected Accounts</h2>
        <div className="space-y-4">
          {/* Spotify */}
          <div className="flex items-center justify-between p-4 bg-gray-50 dark:bg-gray-700 rounded-lg">
            <div className="flex items-center space-x-3">
              <Music className="h-6 w-6 text-green-600" />
              <div>
                <p className="font-medium">Spotify</p>
                {userProfile?.spotify_linked && (
                  <p className="text-sm text-gray-600 dark:text-gray-400">
                    Connected as {userProfile.spotify_user_id}
                  </p>
                )}
              </div>
            </div>
            {userProfile?.spotify_linked && (
              <button
                onClick={() => revokeSpotifyMutation.mutate()}
                disabled={revokeSpotifyMutation.isLoading}
                className="btn-secondary text-sm"
              >
                <LogOut className="h-4 w-4 inline mr-1" />
                Disconnect
              </button>
            )}
          </div>

          {/* Instagram */}
          <div className="flex items-center justify-between p-4 bg-gray-50 dark:bg-gray-700 rounded-lg">
            <div className="flex items-center space-x-3">
              <Instagram className="h-6 w-6 text-pink-600" />
              <div>
                <p className="font-medium">Instagram</p>
                {userProfile?.instagram_linked ? (
                  <p className="text-sm text-gray-600 dark:text-gray-400">
                    Connected as {userProfile.instagram_user_id}
                  </p>
                ) : (
                  <p className="text-sm text-gray-600 dark:text-gray-400">Optional</p>
                )}
              </div>
            </div>
            {userProfile?.instagram_linked ? (
              <button
                onClick={() => revokeInstagramMutation.mutate()}
                disabled={revokeInstagramMutation.isLoading}
                className="btn-secondary text-sm"
              >
                <LogOut className="h-4 w-4 inline mr-1" />
                Disconnect
              </button>
            ) : (
              <button onClick={handleConnectInstagram} className="btn-primary text-sm">
                Connect
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Privacy Notice */}
      <div className="card bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800">
        <h2 className="text-xl font-semibold mb-2 text-blue-900 dark:text-blue-100">
          Privacy & Data
        </h2>
        <ul className="space-y-2 text-sm text-blue-800 dark:text-blue-200">
          <li>• OAuth tokens are encrypted and stored securely</li>
          <li>• Images are stored locally on our servers (not shared)</li>
          <li>• We only use your data to generate song recommendations</li>
          <li>• You can delete all your data at any time</li>
        </ul>
      </div>

      {/* Danger Zone */}
      <div className="card border-2 border-red-200 dark:border-red-800">
        <h2 className="text-xl font-semibold mb-4 text-red-600 dark:text-red-400">
          Danger Zone
        </h2>
        <div className="space-y-4">
          {!showDeleteConfirm ? (
            <button
              onClick={() => setShowDeleteConfirm(true)}
              className="btn-secondary text-red-600 border-red-300 hover:bg-red-50 dark:hover:bg-red-900/20"
            >
              <Trash2 className="h-4 w-4 inline mr-1" />
              Delete Account
            </button>
          ) : (
            <div className="p-4 bg-red-50 dark:bg-red-900/20 rounded-lg">
              <p className="font-medium text-red-800 dark:text-red-200 mb-4">
                Are you sure? This action cannot be undone.
              </p>
              <p className="text-sm text-red-700 dark:text-red-300 mb-4">
                All your data including images, recommendations, and feedback will be permanently
                deleted.
              </p>
              <div className="flex space-x-3">
                <button
                  onClick={() => deleteAccountMutation.mutate()}
                  disabled={deleteAccountMutation.isLoading}
                  className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white font-semibold rounded-lg"
                >
                  Yes, Delete My Account
                </button>
                <button
                  onClick={() => setShowDeleteConfirm(false)}
                  className="btn-secondary"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
