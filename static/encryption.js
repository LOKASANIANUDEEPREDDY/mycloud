// End-to-End Encryption using Web Crypto API
class FileEncryption {
  constructor() {
    this.algorithm = 'AES-GCM';
    this.keyLength = 256;
  }

  // Generate encryption key
  async generateKey() {
    return await crypto.subtle.generateKey(
      {
        name: this.algorithm,
        length: this.keyLength
      },
      true, // extractable
      ['encrypt', 'decrypt']
    );
  }

  // Export key to store/share
  async exportKey(key) {
    const exported = await crypto.subtle.exportKey('jwk', key);
    return JSON.stringify(exported);
  }

  // Import key from storage
  async importKey(keyString) {
    const keyData = JSON.parse(keyString);
    return await crypto.subtle.importKey(
      'jwk',
      keyData,
      {
        name: this.algorithm,
        length: this.keyLength
      },
      true,
      ['encrypt', 'decrypt']
    );
  }

  // Derive key from password
  async deriveKeyFromPassword(password, salt) {
    const encoder = new TextEncoder();
    const passwordBuffer = encoder.encode(password);

    // Import password as key material
    const keyMaterial = await crypto.subtle.importKey(
      'raw',
      passwordBuffer,
      'PBKDF2',
      false,
      ['deriveKey']
    );

    // Derive actual encryption key
    return await crypto.subtle.deriveKey(
      {
        name: 'PBKDF2',
        salt: salt,
        iterations: 100000,
        hash: 'SHA-256'
      },
      keyMaterial,
      {
        name: this.algorithm,
        length: this.keyLength
      },
      true,
      ['encrypt', 'decrypt']
    );
  }

  // Encrypt file
  async encryptFile(file, key) {
    try {
      // Read file as ArrayBuffer
      const fileBuffer = await file.arrayBuffer();

      // Generate initialization vector
      const iv = crypto.getRandomValues(new Uint8Array(12));

      // Encrypt
      const encryptedBuffer = await crypto.subtle.encrypt(
        {
          name: this.algorithm,
          iv: iv
        },
        key,
        fileBuffer
      );

      // Combine IV and encrypted data
      const combined = new Uint8Array(iv.length + encryptedBuffer.byteLength);
      combined.set(iv);
      combined.set(new Uint8Array(encryptedBuffer), iv.length);

      // Create encrypted blob
      const encryptedBlob = new Blob([combined], { type: 'application/octet-stream' });

      return {
        blob: encryptedBlob,
        originalName: file.name,
        originalType: file.type,
        originalSize: file.size
      };
    } catch (error) {
      console.error('Encryption failed:', error);
      throw error;
    }
  }

  // Decrypt file
  async decryptFile(encryptedBlob, key, originalName, originalType) {
    try {
      // Read encrypted data
      const encryptedBuffer = await encryptedBlob.arrayBuffer();
      const encryptedArray = new Uint8Array(encryptedBuffer);

      // Extract IV and data
      const iv = encryptedArray.slice(0, 12);
      const data = encryptedArray.slice(12);

      // Decrypt
      const decryptedBuffer = await crypto.subtle.decrypt(
        {
          name: this.algorithm,
          iv: iv
        },
        key,
        data
      );

      // Create decrypted blob
      const decryptedBlob = new Blob([decryptedBuffer], { type: originalType });

      return new File([decryptedBlob], originalName, { type: originalType });
    } catch (error) {
      console.error('Decryption failed:', error);
      throw error;
    }
  }

  // Generate and store user keys
  async initializeUserKeys(password) {
    // Generate salt
    const salt = crypto.getRandomValues(new Uint8Array(16));

    // Derive key from password
    const key = await this.deriveKeyFromPassword(password, salt);

    // Export key for storage
    const exportedKey = await this.exportKey(key);

    // Store in localStorage (in production, use more secure storage)
    localStorage.setItem('mycloud_encryption_key', exportedKey);
    localStorage.setItem('mycloud_encryption_salt', Array.from(salt).join(','));

    return key;
  }

  // Retrieve user key
  async getUserKey(password) {
    const storedKey = localStorage.getItem('mycloud_encryption_key');
    const storedSalt = localStorage.getItem('mycloud_encryption_salt');

    if (storedKey && storedSalt) {
      // Import stored key
      return await this.importKey(storedKey);
    } else if (password) {
      // Initialize new keys
      return await this.initializeUserKeys(password);
    }

    throw new Error('No encryption key available');
  }
}

// Encryption manager instance
const encryptionManager = new FileEncryption();

// Helper functions for UI integration
async function enableEncryption(password) {
  try {
    await encryptionManager.initializeUserKeys(password);
    localStorage.setItem('mycloud_encryption_enabled', 'true');
    return { success: true, message: 'Encryption enabled successfully' };
  } catch (error) {
    return { success: false, message: error.message };
  }
}

function isEncryptionEnabled() {
  return localStorage.getItem('mycloud_encryption_enabled') === 'true';
}

async function encryptFileForUpload(file, password) {
  try {
    const key = await encryptionManager.getUserKey(password);
    const encrypted = await encryptionManager.encryptFile(file, key);
    
    // Store metadata
    const metadata = {
      originalName: encrypted.originalName,
      originalType: encrypted.originalType,
      originalSize: encrypted.originalSize,
      encrypted: true
    };
    
    // Create new file with .enc extension
    const encryptedFile = new File(
      [encrypted.blob],
      file.name + '.enc',
      { type: 'application/octet-stream' }
    );
    
    return { file: encryptedFile, metadata };
  } catch (error) {
    console.error('File encryption failed:', error);
    throw error;
  }
}

async function decryptDownloadedFile(encryptedBlob, metadata, password) {
  try {
    const key = await encryptionManager.getUserKey(password);
    return await encryptionManager.decryptFile(
      encryptedBlob,
      key,
      metadata.originalName,
      metadata.originalType
    );
  } catch (error) {
    console.error('File decryption failed:', error);
    throw error;
  }
}

// Export for use in other scripts
if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    FileEncryption,
    encryptionManager,
    enableEncryption,
    isEncryptionEnabled,
    encryptFileForUpload,
    decryptDownloadedFile
  };
}
