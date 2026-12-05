import {defineConfig,searchForWorkspaceRoot} from 'vite';
import {fileURLToPath} from 'node:url';
import react from '@vitejs/plugin-react';
export default defineConfig({plugins:[react()],base:'/ui/',build:{outDir:'dist',emptyOutDir:true},server:{fs:{allow:[searchForWorkspaceRoot(process.cwd()),fileURLToPath(new URL('../app/static/staff-guide.md',import.meta.url))]},proxy:{'/api':'http://127.0.0.1:9232','/print':'http://127.0.0.1:9232','/ws':{target:'ws://127.0.0.1:9232',ws:true}}}});
