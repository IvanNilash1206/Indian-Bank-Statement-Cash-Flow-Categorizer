import { defineConfig } from 'vite';
const target=process.env.API_TARGET || 'http://127.0.0.1:8000';
export default defineConfig({server:{host:'127.0.0.1',proxy:{'/api':target,'/ready':target}},preview:{host:'127.0.0.1'}});
