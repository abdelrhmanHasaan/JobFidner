import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '@/lib/api';
import { Send, Loader2, User as UserIcon, Bot, ArrowLeft } from 'lucide-react';

export default function ChatCVCreator() {
  const [messages, setMessages] = useState<any[]>([]);
  const [input, setInput] = useState('');
  const [cvData, setCvData] = useState<any>({});
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isInitializing, setIsInitializing] = useState(true);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();

  // Initialize chat session on mount
  useEffect(() => {
    const initChat = async () => {
      try {
        const { data } = await api.post('/chat/start', {});
        setSessionId(data.session_id);
        setMessages(data.messages);
      } catch (error) {
        console.error("Failed to start chat", error);
      } finally {
        setIsInitializing(false);
      }
    };
    initChat();
  }, []);

  // Scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const sendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || !sessionId || isLoading) return;

    const userMessage = input.trim();
    setInput('');
    setMessages(prev => [...prev, { role: 'user', content: userMessage }]);
    setIsLoading(true);

    try {
      const { data } = await api.post('/chat/message', {
        session_id: sessionId,
        message: userMessage
      });
      
      setMessages(data.messages);
      if (data.cv_data) {
        setCvData(data.cv_data);
      }
    } catch (error) {
      console.error("Message failed", error);
    } finally {
      setIsLoading(false);
    }
  };

  if (isInitializing) {
    return (
      <div className="flex h-[calc(100vh-4rem)] items-center justify-center">
        <div className="flex flex-col items-center gap-4 text-slate-500">
          <Loader2 className="animate-spin w-8 h-8 text-primary" />
          <p className="font-medium animate-pulse">Initializing AI Agent...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-[calc(100vh-4rem)] flex flex-col md:flex-row overflow-hidden border border-slate-200 dark:border-slate-800 rounded-xl bg-white dark:bg-slate-900 shadow-sm">
      
      {/* Left side: Chat Interface */}
      <div className="flex-1 flex flex-col border-r border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/50">
        
        {/* Chat Header */}
        <div className="p-4 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button 
              onClick={() => navigate(-1)}
              className="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              <ArrowLeft size={20} />
            </button>
            <div>
              <h2 className="font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Bot className="text-primary" size={20} />
                AI Career Counselor
              </h2>
              <p className="text-xs text-slate-500 font-medium">Interactive CV Builder</p>
            </div>
          </div>
        </div>

        {/* Chat Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-6">
          {messages.map((msg, idx) => (
            <div key={idx} className={`flex gap-4 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
              <div className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 shadow-sm ${msg.role === 'user' ? 'bg-primary text-white' : 'bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300'}`}>
                {msg.role === 'user' ? <UserIcon size={16} /> : <Bot size={16} />}
              </div>
              
              <div className={`max-w-[75%] rounded-2xl p-4 text-sm shadow-sm ${
                msg.role === 'user' 
                  ? 'bg-primary text-white rounded-tr-sm' 
                  : 'bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-200 border border-slate-100 dark:border-slate-700 rounded-tl-sm'
              }`}>
                <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
              </div>
            </div>
          ))}
          
          {isLoading && (
            <div className="flex gap-4">
              <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0 shadow-sm bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300">
                <Bot size={16} />
              </div>
              <div className="bg-white dark:bg-slate-800 border border-slate-100 dark:border-slate-700 rounded-2xl rounded-tl-sm p-4 shadow-sm flex items-center gap-2">
                <div className="w-2 h-2 rounded-full bg-slate-400 animate-bounce" style={{ animationDelay: '0ms' }} />
                <div className="w-2 h-2 rounded-full bg-slate-400 animate-bounce" style={{ animationDelay: '150ms' }} />
                <div className="w-2 h-2 rounded-full bg-slate-400 animate-bounce" style={{ animationDelay: '300ms' }} />
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Chat Input */}
        <div className="p-4 bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800">
          <form onSubmit={sendMessage} className="relative flex items-center">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={isLoading}
              placeholder="Type your answer..."
              className="w-full pl-4 pr-12 py-3 bg-slate-100 dark:bg-slate-800 border-transparent focus:bg-white dark:focus:bg-slate-900 focus:border-primary focus:ring-1 focus:ring-primary rounded-full transition-all disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={!input.trim() || isLoading}
              className="absolute right-2 p-2 bg-primary text-white rounded-full hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-sm"
            >
              {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            </button>
          </form>
        </div>
      </div>

      {/* Right side: Live CV Preview */}
      <div className="hidden md:flex w-[400px] flex-col bg-white dark:bg-slate-900">
        <div className="p-4 border-b border-slate-200 dark:border-slate-800">
          <h2 className="font-bold text-slate-900 dark:text-white uppercase tracking-wider text-sm flex justify-between items-center">
            Live CV Preview
            {Object.keys(cvData).length > 0 && <span className="text-xs bg-emerald-100 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-400 px-2 py-1 rounded-full animate-pulse">Syncing...</span>}
          </h2>
        </div>
        
        <div className="flex-1 overflow-y-auto p-6 bg-slate-50/50 dark:bg-slate-950/20">
          {Object.keys(cvData).length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center text-slate-400 space-y-4">
              <div className="w-24 h-32 border-2 border-dashed border-slate-300 dark:border-slate-700 rounded-lg flex flex-col items-center justify-center gap-2">
                <div className="w-12 h-2 bg-slate-200 dark:bg-slate-800 rounded-full" />
                <div className="w-8 h-2 bg-slate-200 dark:bg-slate-800 rounded-full" />
                <div className="w-14 h-2 bg-slate-200 dark:bg-slate-800 rounded-full" />
              </div>
              <p className="text-sm font-medium">Chat with the agent to start building your CV</p>
            </div>
          ) : (
            <div className="space-y-8 animate-in fade-in duration-500">
              
              {/* Contact Info */}
              {cvData.contact_info && (
                <div className="text-center pb-6 border-b border-slate-200 dark:border-slate-800">
                  <h1 className="text-2xl font-bold font-heading text-slate-900 dark:text-white mb-2">
                    {cvData.contact_info.name || 'Your Name'}
                  </h1>
                  <div className="flex flex-wrap justify-center gap-3 text-xs text-slate-500">
                    {cvData.contact_info.email && <span>{cvData.contact_info.email}</span>}
                    {cvData.contact_info.phone && <span>• {cvData.contact_info.phone}</span>}
                    {cvData.contact_info.location && <span>• {cvData.contact_info.location}</span>}
                  </div>
                </div>
              )}

              {/* Summary */}
              {cvData.summary && (
                <div className="space-y-2">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-slate-400">Professional Summary</h3>
                  <p className="text-sm text-slate-700 dark:text-slate-300 leading-relaxed">{cvData.summary}</p>
                </div>
              )}

              {/* Experience */}
              {cvData.experience && cvData.experience.length > 0 && (
                <div className="space-y-4">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-slate-400 border-b border-slate-100 dark:border-slate-800 pb-2">Experience</h3>
                  <div className="space-y-4">
                    {cvData.experience.map((exp: any, i: number) => (
                      <div key={i}>
                        <div className="flex justify-between items-baseline mb-1">
                          <h4 className="font-semibold text-slate-900 dark:text-white">{exp.role}</h4>
                          <span className="text-xs text-slate-500 font-medium">{exp.duration}</span>
                        </div>
                        <p className="text-sm text-primary font-medium mb-2">{exp.company}</p>
                        <p className="text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{exp.description}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Education */}
              {cvData.education && cvData.education.length > 0 && (
                <div className="space-y-4">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-slate-400 border-b border-slate-100 dark:border-slate-800 pb-2">Education</h3>
                  <div className="space-y-4">
                    {cvData.education.map((edu: any, i: number) => (
                      <div key={i}>
                        <div className="flex justify-between items-baseline mb-1">
                          <h4 className="font-semibold text-slate-900 dark:text-white">{edu.degree}</h4>
                          <span className="text-xs text-slate-500 font-medium">{edu.year}</span>
                        </div>
                        <p className="text-sm text-slate-600 dark:text-slate-400">{edu.institution}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Skills */}
              {cvData.skills && cvData.skills.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-slate-400 border-b border-slate-100 dark:border-slate-800 pb-2">Skills</h3>
                  <div className="flex flex-wrap gap-2">
                    {cvData.skills.map((skill: string, i: number) => (
                      <span key={i} className="px-2 py-1 bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 rounded-md text-xs font-medium">
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>
              )}

            </div>
          )}
        </div>
      </div>
    </div>
  );
}
