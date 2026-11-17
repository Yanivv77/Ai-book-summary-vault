import { defineConfig } from '@hey-api/openapi-ts'

// The spec is exported straight from the FastAPI app (`npm run openapi:export`),
// so codegen works without a running server. Never edit `src/client` by hand.
export default defineConfig({
  input: './openapi.json',
  output: { path: 'src/client' },
  plugins: [
    '@hey-api/typescript',
    '@hey-api/sdk',
    { name: '@hey-api/client-fetch', throwOnError: true },
    { name: '@tanstack/react-query', queryOptions: true, mutationOptions: true, queryKeys: true },
  ],
})
