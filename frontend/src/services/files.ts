import axios from 'axios';
import api from './api';
import { FileItem, Folder } from '../types';

async function computeSha256Hex(file: File): Promise<string | undefined> {
  try {
    if (!window.crypto?.subtle || file.size > 100 * 1024 * 1024) {
      return undefined;
    }
    const buffer = await file.arrayBuffer();
    const digest = await window.crypto.subtle.digest('SHA-256', buffer);
    return Array.from(new Uint8Array(digest))
      .map((b) => b.toString(16).padStart(2, '0'))
      .join('');
  } catch {
    return undefined;
  }
}

export interface Breadcrumb {
  id: string | null;
  name: string;
  path: string;
}

export interface FolderDetails {
  folder: Folder | null;
  breadcrumbs: Breadcrumb[];
  subfolders: Folder[];
  files: FileItem[];
}

export const fileService = {
  // Folder Operations
  async getFolderDetails(folderId: string = 'root'): Promise<FolderDetails> {
    const res = await api.get<FolderDetails>(`/folders/${folderId}`);
    return res.data;
  },

  async createFolder(name: string, parentId?: string | null, color?: string): Promise<Folder> {
    const res = await api.post<Folder>('/folders/', {
      name,
      parent_id: parentId || null,
      color: color || '#4F46E5',
    });
    return res.data;
  },

  async renameFolder(folderId: string, name: string): Promise<Folder> {
    const res = await api.put<Folder>(`/folders/${folderId}`, { name });
    return res.data;
  },

  async deleteFolder(folderId: string): Promise<void> {
    await api.delete(`/folders/${folderId}`);
  },

  // File Operations
  async uploadFile(
    file: File,
    folderId?: string | null,
    onProgress?: (percent: number) => void,
    autoSort?: boolean
  ): Promise<FileItem> {
    // 1. Attempt Direct-to-S3 Pre-Signed Upload with client-side Web Crypto SHA-256
    try {
      const contentType = file.type || 'application/octet-stream';
      const presigned = await api.post<{
        upload_url: string;
        storage_key: string;
        headers: Record<string, string>;
        direct_cloud?: boolean;
      }>('/files/presigned-upload', {
        filename: file.name,
        content_type: contentType,
        size_bytes: Math.max(1, file.size),
        folder_id: folderId || null,
        auto_sort: Boolean(autoSort),
      });

      if (presigned.data.direct_cloud && presigned.data.upload_url.startsWith('http')) {
        const checksum = await computeSha256Hex(file);
        await axios.put(presigned.data.upload_url, file, {
          headers: {
            'Content-Type': contentType,
          },
          onUploadProgress: (progressEvent) => {
            if (progressEvent.total && onProgress) {
              const percent = Math.round((progressEvent.loaded * 95) / progressEvent.total);
              onProgress(percent);
            }
          },
        });

        const confirmed = await api.post<FileItem>('/files/confirm-upload', {
          filename: file.name,
          storage_key: presigned.data.storage_key,
          size_bytes: Math.max(1, file.size),
          mime_type: contentType,
          folder_id: folderId || null,
          checksum_sha256: checksum,
          auto_sort: Boolean(autoSort),
        });
        onProgress?.(100);
        return confirmed.data;
      }
    } catch (presignErr: any) {
      // If quota exceeded (400), surface error immediately; otherwise fall back to API stream upload
      if (presignErr?.response?.status === 400) {
        throw presignErr;
      }
    }

    // 2. Local / Fallback Multipart Upload through API
    const formData = new FormData();
    formData.append('file', file);
    if (folderId) {
      formData.append('folder_id', folderId);
    }
    if (autoSort) {
      formData.append('auto_sort', 'true');
    }

    const res = await api.post<FileItem>('/files/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (progressEvent.total && onProgress) {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          onProgress(percent);
        }
      },
    });
    return res.data;
  },

  async renameFile(fileId: string, name: string): Promise<FileItem> {
    const res = await api.put<FileItem>(`/files/${fileId}`, { name });
    return res.data;
  },

  async listFiles(params?: {
    folder_id?: string;
    search?: string;
    only_favorites?: boolean;
    category?: string;
  }): Promise<FileItem[]> {
    const res = await api.get<FileItem[]>('/files/', { params });
    return res.data;
  },

  async toggleFavorite(fileId: string, currentStatus: boolean): Promise<FileItem> {
    const res = await api.put<FileItem>(`/files/${fileId}`, {
      is_favorite: !currentStatus,
    });
    return res.data;
  },

  async deleteFile(fileId: string): Promise<void> {
    await api.delete(`/files/${fileId}`);
  },

  async downloadFile(fileId: string, fileName: string): Promise<void> {
    // Prefer Direct-from-S3 pre-signed download when cloud storage is enabled
    try {
      const presigned = await api.get<{ download_url: string; direct_cloud?: boolean }>(
        `/files/${fileId}/presigned-download`
      );
      if (presigned.data.direct_cloud && presigned.data.download_url.startsWith('http')) {
        const fileRes = await axios.get(presigned.data.download_url, {
          responseType: 'blob',
        });
        const url = window.URL.createObjectURL(new Blob([fileRes.data]));
        const link = document.createElement('a');
        link.href = url;
        link.setAttribute('download', fileName);
        document.body.appendChild(link);
        link.click();
        link.remove();
        window.URL.revokeObjectURL(url);
        return;
      }
    } catch {
      // Fall back to authenticated backend streaming download
    }

    const res = await api.get(`/files/${fileId}/download`, {
      responseType: 'blob',
    });

    // Create a temporary link and trigger browser download
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', fileName);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
