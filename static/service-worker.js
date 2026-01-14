// Service Worker for Offline Mode
const CACHE_NAME = 'mycloud-v1';
const STATIC_ASSETS = [
  '/',
  '/static/dark-mode.js',
  '/choice',
  '/dashboard'
];

// Install event - cache static assets
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      console.log('Caching static assets');
      return cache.addAll(STATIC_ASSETS);
    })
  );
  self.skipWaiting();
});

// Activate event - clean up old caches
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((cacheName) => {
          if (cacheName !== CACHE_NAME) {
            console.log('Deleting old cache:', cacheName);
            return caches.delete(cacheName);
          }
        })
      );
    })
  );
  self.clients.claim();
});

// Fetch event - serve from cache when offline
self.addEventListener('fetch', (event) => {
  // Skip non-GET requests
  if (event.request.method !== 'GET') {
    return;
  }

  event.respondWith(
    caches.match(event.request).then((cachedResponse) => {
      // Return cached response if available
      if (cachedResponse) {
        // Still fetch from network in background to update cache
        fetch(event.request).then((response) => {
          if (response && response.status === 200) {
            caches.open(CACHE_NAME).then((cache) => {
              cache.put(event.request, response.clone());
            });
          }
        });
        return cachedResponse;
      }

      // Fetch from network
      return fetch(event.request).then((response) => {
        // Don't cache non-successful responses
        if (!response || response.status !== 200 || response.type === 'error') {
          return response;
        }

        // Cache successful responses
        const responseToCache = response.clone();
        caches.open(CACHE_NAME).then((cache) => {
          cache.put(event.request, responseToCache);
        });

        return response;
      }).catch(() => {
        // Return offline page or error
        return new Response(
          '<html><body><h1>Offline</h1><p>You are currently offline. Please check your connection.</p></body></html>',
          { headers: { 'Content-Type': 'text/html' } }
        );
      });
    })
  );
});

// Handle background sync for uploads
self.addEventListener('sync', (event) => {
  if (event.tag === 'upload-sync') {
    event.waitUntil(syncPendingUploads());
  }
});

async function syncPendingUploads() {
  // Retrieve pending uploads from IndexedDB
  const db = await openDB();
  const tx = db.transaction('pending-uploads', 'readonly');
  const store = tx.objectStore('pending-uploads');
  const uploads = await store.getAll();

  // Process each pending upload
  for (const upload of uploads) {
    try {
      const formData = new FormData();
      formData.append('file', upload.file);
      if (upload.password) {
        formData.append('file_password', upload.password);
      }

      const response = await fetch('/upload', {
        method: 'POST',
        body: formData
      });

      if (response.ok) {
        // Remove from pending queue
        const deleteTx = db.transaction('pending-uploads', 'readwrite');
        const deleteStore = deleteTx.objectStore('pending-uploads');
        await deleteStore.delete(upload.id);
      }
    } catch (error) {
      console.error('Failed to sync upload:', error);
    }
  }
}

function openDB() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open('mycloud-offline', 1);

    request.onerror = () => reject(request.error);
    request.onsuccess = () => resolve(request.result);

    request.onupgradeneeded = (event) => {
      const db = event.target.result;
      if (!db.objectStoreNames.contains('pending-uploads')) {
        db.createObjectStore('pending-uploads', { keyPath: 'id', autoIncrement: true });
      }
      if (!db.objectStoreNames.contains('file-metadata')) {
        db.createObjectStore('file-metadata', { keyPath: 'path' });
      }
    };
  });
}
