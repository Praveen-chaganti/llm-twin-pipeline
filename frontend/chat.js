// LLM Twin Chat - Vue.js Application

const API_BASE = "http://localhost:8000";
const WS_BASE = "ws://localhost:8000";

const app = Vue.createApp({
    data() {
        return {
            // Conversations
            conversations: [],
            currentConversation: null,
            currentMessages: [],
            newConvTitle: "",
            showNewConversationModal: false,

            // Chat
            userMessage: "",
            isLoading: false,

            // Tasks
            activeTasks: [],
            selectedTask: null,
            selectedTaskLogs: [],
            selectedTaskWs: null,

            // Connection
            wsConnected: false,
        };
    },

    computed: {
        userId() {
            return localStorage.getItem("userId") || "web-user-" + Date.now();
        },
    },

    methods: {
        async loadConversations() {
            try {
                const response = await fetch(`${API_BASE}/conversations/${this.userId}`);
                const data = await response.json();
                this.conversations = data.conversations || [];

                if (this.conversations.length > 0 && !this.currentConversation) {
                    this.selectConversation(this.conversations[0]);
                }
            } catch (error) {
                console.error("Error loading conversations:", error);
            }
        },

        async selectConversation(conv) {
            this.currentConversation = conv;
            this.userMessage = "";
            await this.loadConversationHistory();
            this.scrollToBottom();
        },

        async loadConversationHistory() {
            if (!this.currentConversation) return;

            try {
                const response = await fetch(
                    `${API_BASE}/conversations/${this.currentConversation.id}/history?limit=20`
                );
                const data = await response.json();
                this.currentMessages = data.messages || [];
                this.scrollToBottom();
            } catch (error) {
                console.error("Error loading history:", error);
            }
        },

        async createConversation() {
            if (!this.newConvTitle.trim()) return;

            try {
                const response = await fetch(`${API_BASE}/conversations`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        user_id: this.userId,
                        title: this.newConvTitle,
                    }),
                });

                if (response.ok) {
                    const conv = await response.json();
                    this.conversations.unshift(conv);
                    this.selectConversation(conv);
                    this.newConvTitle = "";
                    this.showNewConversationModal = false;
                }
            } catch (error) {
                console.error("Error creating conversation:", error);
            }
        },

        async sendMessage() {
            if (!this.userMessage.trim() || !this.currentConversation || this.isLoading) return;

            const message = this.userMessage.trim();
            this.userMessage = "";
            this.isLoading = true;

            try {
                const response = await fetch(`${API_BASE}/chat`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        conversation_id: this.currentConversation.id,
                        message: message,
                    }),
                });

                const data = await response.json();

                // Add user message
                this.currentMessages.push({
                    id: data.message_id,
                    role: "user",
                    content: message,
                    created_at: new Date().toISOString(),
                });

                // Add assistant response
                this.currentMessages.push({
                    id: Math.random(),
                    role: "assistant",
                    content: data.response,
                    created_at: new Date().toISOString(),
                });

                // If task was created, monitor it
                if (data.task_id) {
                    this.addTask({
                        id: data.task_id,
                        type: data.task_type,
                        status: data.status,
                        progress: 0,
                        created_at: new Date().toISOString(),
                    });

                    // Connect WebSocket to monitor progress
                    this.connectTaskWebSocket(data.task_id);
                }

                this.scrollToBottom();
            } catch (error) {
                console.error("Error sending message:", error);
                this.currentMessages.push({
                    id: Math.random(),
                    role: "assistant",
                    content: "Error: Failed to send message. Please try again.",
                    created_at: new Date().toISOString(),
                });
            } finally {
                this.isLoading = false;
            }
        },

        async loadActiveTasks() {
            if (!this.currentConversation) return;

            try {
                const response = await fetch(
                    `${API_BASE}/tasks/${this.currentConversation.id}/list?status=running`
                );
                const data = await response.json();
                this.activeTasks = data.tasks || [];

                // Load task details for each
                for (const task of this.activeTasks) {
                    const taskResponse = await fetch(`${API_BASE}/tasks/${task.id}`);
                    const taskData = await taskResponse.json();
                    Object.assign(task, taskData);
                }
            } catch (error) {
                console.error("Error loading tasks:", error);
            }
        },

        addTask(task) {
            const existingIdx = this.activeTasks.findIndex(t => t.id === task.id);
            if (existingIdx >= 0) {
                this.activeTasks.splice(existingIdx, 1, task);
            } else {
                this.activeTasks.push(task);
            }
        },

        connectTaskWebSocket(taskId) {
            try {
                const ws = new WebSocket(`${WS_BASE}/ws/tasks/${taskId}`);

                ws.onopen = () => {
                    this.wsConnected = true;
                    ws.send("status");
                };

                ws.onmessage = (event) => {
                    const message = JSON.parse(event.data);
                    const data = message.data;

                    if (data.type === "progress") {
                        this.updateTaskProgress(taskId, data.progress);
                    } else if (data.type === "status") {
                        this.updateTaskStatus(taskId, data.status);
                    } else if (data.type === "log") {
                        this.addTaskLog(taskId, data.log);
                    } else if (data.type === "error") {
                        this.updateTaskError(taskId, data.error);
                    }
                };

                ws.onclose = () => {
                    this.wsConnected = false;
                };

                ws.onerror = (error) => {
                    console.error("WebSocket error:", error);
                };

                // Keep alive
                setInterval(() => {
                    if (ws.readyState === WebSocket.OPEN) {
                        ws.send("ping");
                    }
                }, 30000);
            } catch (error) {
                console.error("Error connecting WebSocket:", error);
            }
        },

        updateTaskProgress(taskId, progress) {
            const task = this.activeTasks.find(t => t.id === taskId);
            if (task) {
                task.progress = progress;
            }
            if (this.selectedTask?.id === taskId) {
                this.selectedTask.progress = progress;
            }
        },

        updateTaskStatus(taskId, status) {
            const task = this.activeTasks.find(t => t.id === taskId);
            if (task) {
                task.status = status;
                if (status === "completed" || status === "failed") {
                    // Remove from active after a delay
                    setTimeout(() => {
                        this.activeTasks = this.activeTasks.filter(t => t.id !== taskId);
                    }, 5000);
                }
            }
            if (this.selectedTask?.id === taskId) {
                this.selectedTask.status = status;
            }
        },

        addTaskLog(taskId, log) {
            if (this.selectedTask?.id === taskId) {
                this.selectedTaskLogs.push(log);
                this.$nextTick(() => {
                    const logsContainer = this.$refs.logsContainer;
                    if (logsContainer) {
                        logsContainer.scrollTop = logsContainer.scrollHeight;
                    }
                });
            }
        },

        updateTaskError(taskId, error) {
            const task = this.activeTasks.find(t => t.id === taskId);
            if (task) {
                task.error = error;
            }
            if (this.selectedTask?.id === taskId) {
                this.selectedTask.error = error;
            }
        },

        async selectTask(task) {
            this.selectedTask = task;
            this.selectedTaskLogs = task.logs || [];

            // Connect WebSocket to get live logs
            this.connectTaskWebSocket(task.id);
        },

        formatDate(dateStr) {
            const date = new Date(dateStr);
            return date.toLocaleDateString();
        },

        formatTime(dateStr) {
            const date = new Date(dateStr);
            return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
        },

        formatDateTime(dateStr) {
            const date = new Date(dateStr);
            return date.toLocaleString();
        },

        formatTaskType(type) {
            const names = {
                "collect_data": "Collect Data",
                "fine_tune": "Fine-Tune",
                "evaluate": "Evaluate",
                "optimize": "Optimize",
                "inference": "Inference Server",
                "cdc": "CDC",
                "streaming": "Streaming",
                "monitoring": "Monitoring",
            };
            return names[type] || type;
        },

        scrollToBottom() {
            this.$nextTick(() => {
                const container = this.$refs.messagesContainer;
                if (container) {
                    container.scrollTop = container.scrollHeight;
                }
            });
        },
    },

    mounted() {
        localStorage.setItem("userId", this.userId);
        this.loadConversations();
        this.loadActiveTasks();

        // Refresh tasks every 5 seconds
        setInterval(() => this.loadActiveTasks(), 5000);

        // Check WebSocket status
        setInterval(() => {
            fetch(`${API_BASE}/ws/status`)
                .then(r => r.json())
                .then(data => {
                    this.wsConnected = data.total_connections > 0;
                });
        }, 10000);
    },
});

app.mount("#app");
