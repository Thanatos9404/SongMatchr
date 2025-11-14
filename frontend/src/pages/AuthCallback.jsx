import { useEffect } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { Loader } from 'lucide-react'
import useAuthStore from '../stores/authStore'
import { userAPI } from '../services/api'

export default function AuthCallback() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const { setAuth } = useAuthStore()

  useEffect(() => {
    const token = searchParams.get('token')

    if (token) {
      // Get user profile
      userAPI
        .getProfile()
        .then((response) => {
          setAuth(token, response.data)
          navigate('/')
        })
        .catch((error) => {
          console.error('Failed to get user profile:', error)
          navigate('/')
        })
    } else {
      navigate('/')
    }
  }, [searchParams, setAuth, navigate])

  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] space-y-4">
      <Loader className="h-12 w-12 text-primary-600 animate-spin" />
      <p className="text-lg text-gray-600 dark:text-gray-300">Completing authentication...</p>
    </div>
  )
}
