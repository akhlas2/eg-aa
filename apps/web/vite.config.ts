import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const backend = 'http://localhost:3000';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    // Same paths as on the cluster, where the backend serves both the API and this app.
    proxy: {
      '/api': backend,
      '/health': backend,
      '/ready': backend,
    },
  },
});
