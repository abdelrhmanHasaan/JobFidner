import { useState, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { useNavigate } from 'react-router-dom';
import { useMutation } from '@tanstack/react-query';
import { UploadCloud, File, AlertCircle, Loader2 } from 'lucide-react';
import { api } from '@/lib/api';

export default function UploadCV() {
  const [file, setFile] = useState<File | null>(null);
  const [errorMsg, setErrorMsg] = useState('');
  const navigate = useNavigate();

  const uploadMutation = useMutation({
    mutationFn: async (uploadFile: File) => {
      const formData = new FormData();
      formData.append('cv', uploadFile);
      const { data } = await api.post('/cv/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      return data;
    },
    onSuccess: (data) => {
      if (data.clarifyingQuestions && data.clarifyingQuestions.length > 0) {
        navigate(`/cv/${data.cv_id}/clarify`);
      } else {
        navigate(`/cv/${data.cv_id}/search`);
      }
    },
    onError: (error: any) => {
      setErrorMsg(error.response?.data?.detail?.message || 'Failed to upload CV. Please try again.');
    },
  });

  const onDrop = useCallback((acceptedFiles: File[]) => {
    setErrorMsg('');
    if (acceptedFiles.length > 0) {
      setFile(acceptedFiles[0]);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx']
    },
    maxFiles: 1,
    maxSize: 5 * 1024 * 1024, // 5MB
    onDropRejected: (fileRejections) => {
      const rejection = fileRejections[0];
      if (rejection.errors[0]?.code === 'file-too-large') {
        setErrorMsg('File is too large. Maximum size is 5MB.');
      } else if (rejection.errors[0]?.code === 'file-invalid-type') {
        setErrorMsg('Invalid file type. Only PDF and DOCX are supported.');
      } else {
        setErrorMsg(rejection.errors[0]?.message || 'File upload rejected.');
      }
    }
  });

  const handleUpload = () => {
    if (file) {
      uploadMutation.mutate(file);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-8">
      <div>
        <h1 className="text-3xl font-heading font-bold text-slate-900 dark:text-white">
          Upload Your CV
        </h1>
        <p className="text-slate-500 mt-1">
          Upload your existing CV in PDF or DOCX format. We will extract the data to match you with jobs.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-sm overflow-hidden">
        <div className="p-8">
          {errorMsg && (
            <div className="mb-6 bg-destructive/10 text-destructive p-4 rounded-lg flex items-start gap-3">
              <AlertCircle size={20} className="shrink-0 mt-0.5" />
              <p className="text-sm font-medium">{errorMsg}</p>
            </div>
          )}

          {!file ? (
            <div
              {...getRootProps()}
              className={`border-2 border-dashed rounded-xl p-12 text-center cursor-pointer transition-colors ${
                isDragActive
                  ? 'border-primary bg-primary/5'
                  : 'border-slate-300 dark:border-slate-700 hover:border-primary/50 hover:bg-slate-50 dark:hover:bg-slate-800/50'
              }`}
            >
              <input {...getInputProps()} />
              <UploadCloud size={48} className="mx-auto text-slate-400 mb-4" />
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-1">
                Drag and drop your CV here
              </h3>
              <p className="text-sm text-slate-500 mb-4">
                or click to browse from your computer
              </p>
              <p className="text-xs text-slate-400 font-medium">
                Supported formats: PDF, DOCX (Max 5MB)
              </p>
            </div>
          ) : (
            <div className="space-y-6">
              <div className="border border-slate-200 dark:border-slate-700 rounded-xl p-6 flex items-center justify-between bg-slate-50 dark:bg-slate-800/50">
                <div className="flex items-center gap-4">
                  <div className="p-3 bg-primary/10 text-primary rounded-lg">
                    <File size={24} />
                  </div>
                  <div>
                    <h3 className="font-medium text-slate-900 dark:text-white truncate max-w-sm">
                      {file.name}
                    </h3>
                    <p className="text-sm text-slate-500 mt-0.5">
                      {(file.size / 1024 / 1024).toFixed(2)} MB
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => setFile(null)}
                  disabled={uploadMutation.isPending}
                  className="text-sm font-medium text-slate-500 hover:text-slate-700 dark:hover:text-slate-300 disabled:opacity-50"
                >
                  Remove
                </button>
              </div>

              <div className="flex justify-end gap-3">
                <button
                  onClick={() => setFile(null)}
                  disabled={uploadMutation.isPending}
                  className="px-5 py-2.5 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 disabled:opacity-50"
                >
                  Cancel
                </button>
                <button
                  onClick={handleUpload}
                  disabled={uploadMutation.isPending}
                  className="px-5 py-2.5 text-sm font-medium text-white bg-primary hover:bg-primary/90 rounded-lg disabled:opacity-50 flex items-center gap-2"
                >
                  {uploadMutation.isPending ? (
                    <>
                      <Loader2 size={18} className="animate-spin" />
                      Analyzing CV...
                    </>
                  ) : (
                    <>
                      <UploadCloud size={18} />
                      Extract & Analyze
                    </>
                  )}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
      
      {uploadMutation.isPending && (
        <div className="text-center p-6 bg-blue-50 dark:bg-blue-900/20 text-blue-800 dark:text-blue-300 rounded-xl">
          <p className="font-medium flex justify-center items-center gap-2">
            <Loader2 className="animate-spin" size={18} />
            Our AI is reading your CV and extracting your skills...
          </p>
          <p className="text-sm mt-2 opacity-80">This usually takes about 10-15 seconds.</p>
        </div>
      )}
    </div>
  );
}
