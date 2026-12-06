import { mergeConfig } from 'vite'
import base from '../vite.config.js'
export default mergeConfig(base, {server:{host:'127.0.0.1',port:5173,proxy:{'/api':{target:'http://127.0.0.1:18765',changeOrigin:true}}}})
