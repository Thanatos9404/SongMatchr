import axios from 'axios'
import useAuthStore from '../stores/authStore'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Add auth token to requests
api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().token
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Handle 401 responses
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      useAuthStore.getState().logout()
    }
    return Promise.reject(error)
  }
)

// Auth endpoints
export const authAPI = {
  getSpotifyAuthUrl: () => api.get('/api/auth/spotify'),
  getInstagramAuthUrl: () => api.get('/api/auth/instagram'),
  revokeSpotify: () => api.post('/api/auth/spotify/revoke'),
  revokeInstagram: () => api.post('/api/auth/instagram/revoke'),
}

// User endpoints
export const userAPI = {
  getProfile: () => api.get('/api/users/me'),
  updateProfile: (data) => api.patch('/api/users/me', data),
  deleteAccount: () => api.delete('/api/users/me'),
}

// Image endpoints
export const imageAPI = {
  upload: (file) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post('/api/images/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
  },
  getImage: (imageId) => api.get(`/api/images/${imageId}`),
  listImages: (params) => api.get('/api/images', { params }),
  deleteImage: (imageId) => api.delete(`/api/images/${imageId}`),
}

// Recommendation endpoints
export const recommendationAPI = {
  getSuggestions: (imageId) => api.post('/api/recommendations/suggest', { image_id: imageId }),
  getHistory: (params) => api.get('/api/recommendations/history', { params }),
}

// Feedback endpoints
export const feedbackAPI = {
  submit: (data) => api.post('/api/feedback', data),
  get: (recommendationId) => api.get(`/api/feedback/${recommendationId}`),
}

// Admin endpoints
export const adminAPI = {
  getStats: () => api.get('/api/admin/stats'),
  getMetrics: (params) => api.get('/api/admin/metrics', { params }),
  getTrending: (params) => api.get('/api/admin/trending', { params }),
}

export default api
