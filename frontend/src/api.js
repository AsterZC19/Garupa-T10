import axios from 'axios'
const api = axios.create({ baseURL: '' }) // same-origin; proxied in vite dev
export default api
