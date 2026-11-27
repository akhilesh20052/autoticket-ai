// AutoTicket AI - Frontend Reactive State & WebSocket Controller

document.addEventListener('alpine:init', () => {
    Alpine.data('dashboard', () => ({
        // State
        activeTab: 'tickets', // 'analytics', 'tickets', 'customer_portal', 'playground'
        viewMode: 'table', // 'table' or 'kanban'
        selectedQuickFilter: 'all',
        currentUser: null,
        authToken: localStorage.getItem('autoticket_token') || '',
        
        // Data
        metrics: {
            total_tickets: 0,
            open_tickets: 0,
            in_progress_tickets: 0,
            resolved_tickets: 0,
            urgent_tickets: 0,
            avg_resolution_hours: 0,
            ai_automation_rate: 0,
            avg_customer_sentiment_score: 0,
            avg_csat_score: 4.8,
            total_csat_responses: 0,
            sla_breached_count: 0,
            sla_at_risk_count: 0
        },
        tickets: [],
        agents: [],
        agentLeaderboard: [],
        selectedTicket: null,
        
        // Filters
        filterStatus: '',
        filterPriority: '',
        filterCategory: '',
        filterSla: '',
        searchQuery: '',
        
        // Forms & Inputs
        newTicket: {
            title: '',
            description: '',
            category: ''
        },
        replyContent: '',
        isInternalNote: false,
        selectedTone: 'empathetic',
        toneLoading: false,
        
        // Deflection & Self-Service
        deflectionArticles: [],
        deflectionMatchFound: false,
        deflectedTicketsCount: 3,

        // CSAT Input
        csatRating: 5,
        csatFeedback: '',
        csatSubmitting: false,
        
        // AI Playground
        playgroundInput: {
            title: 'Unauthorized recurring billing on my account',
            description: 'I was charged $120 twice yesterday for an enterprise add-on that I cancelled two weeks ago. Please refund this immediate charge or I will notify my bank!',
            customer_name: 'Alex Johnson'
        },
        playgroundResult: null,
        playgroundLoading: false,
        
        // Modals & UI
        showNewTicketModal: false,
        ticketDrawerOpen: false,
        showIncidentReportModal: false,
        wsConnected: false,
        notificationMessage: '',
        notificationType: 'info',
        chartsInitialized: false,

        // Initialize
        async init() {
            await this.checkAuth();
            await this.loadAgents();
            await this.loadTickets();
            await this.loadAnalytics();
            this.initWebSocket();
        },

        // Auth
        async checkAuth() {
            try {
                const res = await fetch('/api/v1/auth/me', {
                    headers: this.getAuthHeaders()
                });
                if (res.ok) {
                    this.currentUser = await res.json();
                } else {
                    await this.switchDemoUser('admin');
                }
            } catch (e) {
                console.error("Auth check failed:", e);
                await this.switchDemoUser('admin');
            }
        },

        getAuthHeaders() {
            const headers = { 'Content-Type': 'application/json' };
            if (this.authToken) {
                headers['Authorization'] = `Bearer ${this.authToken}`;
            }
            return headers;
        },

        async switchDemoUser(role) {
            const creds = {
                admin: { email: 'admin@autoticket.ai', password: 'AdminPassword123!' },
                agent: { email: 'sarah.agent@autoticket.ai', password: 'AgentPassword123!' },
                customer: { email: 'michael.customer@acme.com', password: 'CustomerPassword123!' }
            };

            const target = creds[role] || creds.admin;
            try {
                const res = await fetch('/api/v1/auth/login', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(target)
                });
                if (res.ok) {
                    const data = await res.json();
                    this.authToken = data.access_token;
                    localStorage.setItem('autoticket_token', data.access_token);
                    this.currentUser = data.user;
                    this.showToast(`Switched profile to: ${this.currentUser.full_name} (${this.currentUser.role.toUpperCase()})`, 'success');
                    await this.loadTickets();
                    await this.loadAnalytics();
                }
            } catch (err) {
                console.error("Login failed:", err);
            }
        },

        // WebSockets
        initWebSocket() {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            const wsUrl = `${protocol}//${window.location.host}/api/v1/ws/tickets`;
            
            try {
                const socket = new WebSocket(wsUrl);
                
                socket.onopen = () => {
                    this.wsConnected = true;
                    setInterval(() => {
                        if (socket.readyState === WebSocket.OPEN) {
                            socket.send("ping");
                        }
                    }, 30000);
                };

                socket.onmessage = async (event) => {
                    try {
                        const msg = JSON.parse(event.data);
                        if (msg.type === 'ticket_created') {
                            this.showToast(`✨ New Ticket: ${msg.data.ticket_number} - ${msg.data.title}`, 'info');
                            await this.loadTickets();
                            await this.loadAnalytics();
                        } else if (msg.type === 'ticket_updated') {
                            this.showToast(`Status updated on ${msg.data.ticket_number} by ${msg.data.updated_by}`, 'info');
                            await this.loadTickets();
                            if (this.selectedTicket && this.selectedTicket.id === msg.data.id) {
                                await this.openTicketDetails(this.selectedTicket.id);
                            }
                        } else if (msg.type === 'message_added') {
                            if (this.selectedTicket && this.selectedTicket.id === msg.data.ticket_id) {
                                await this.openTicketDetails(this.selectedTicket.id);
                            }
                        } else if (msg.type === 'csat_rated') {
                            this.showToast(`⭐ Customer rated ${msg.data.ticket_number}: ${msg.data.rating}/5 stars!`, 'success');
                            await this.loadAnalytics();
                        }
                    } catch (e) {}
                };

                socket.onclose = () => {
                    this.wsConnected = false;
                    setTimeout(() => this.initWebSocket(), 5000);
                };
            } catch (e) {
                console.warn("WebSocket not supported or failed:", e);
            }
        },

        // Self-Service AI Deflection
        async checkDeflection() {
            if (!this.newTicket.title || this.newTicket.title.trim().length < 4) {
                this.deflectionArticles = [];
                this.deflectionMatchFound = false;
                return;
            }

            try {
                const res = await fetch('/api/v1/ai/deflect', {
                    method: 'POST',
                    headers: this.getAuthHeaders(),
                    body: JSON.stringify({
                        title: this.newTicket.title,
                        description: this.newTicket.description || ''
                    })
                });
                if (res.ok) {
                    const data = await res.json();
                    this.deflectionArticles = data.recommended_articles || [];
                    this.deflectionMatchFound = data.has_high_confidence_match;
                    if (data.suggested_category && !this.newTicket.category) {
                        this.newTicket.category = data.suggested_category;
                    }
                }
            } catch (e) {
                console.error("Deflection check failed:", e);
            }
        },

        solveWithDeflection(articleTitle) {
            this.deflectedTicketsCount++;
            this.newTicket = { title: '', description: '', category: '' };
            this.deflectionArticles = [];
            this.deflectionMatchFound = false;
            this.showToast(`🎉 Ticket avoided! Solution from '${articleTitle}' was helpful.`, 'success');
        },

        // SLA Calculation Helper
        formatSla(ticket) {
            if (!ticket.sla_deadline) return { text: '24h SLA', status: 'normal' };
            if (ticket.status === 'resolved' || ticket.status === 'closed') {
                return { text: 'SLA Met', status: 'resolved' };
            }

            const now = new Date();
            const deadline = new Date(ticket.sla_deadline);
            const diffMs = deadline - now;

            if (diffMs < 0) {
                const overdueMins = Math.abs(Math.round(diffMs / 60000));
                const hours = Math.floor(overdueMins / 60);
                const mins = overdueMins % 60;
                return {
                    text: `🚨 Breached (${hours > 0 ? hours + 'h ' : ''}${mins}m ago)`,
                    status: 'breached'
                };
            }

            const remainingMins = Math.round(diffMs / 60000);
            const hours = Math.floor(remainingMins / 60);
            const mins = remainingMins % 60;

            if (remainingMins <= 120) {
                return {
                    text: `⚠️ At Risk: ${hours > 0 ? hours + 'h ' : ''}${mins}m`,
                    status: 'risk'
                };
            }

            return {
                text: `⏳ ${hours > 0 ? hours + 'h ' : ''}${mins}m left`,
                status: 'normal'
            };
        },

        // Tickets
        async loadTickets() {
            try {
                let url = `/api/v1/tickets?limit=100`;
                if (this.filterStatus) url += `&status=${this.filterStatus}`;
                if (this.filterPriority) url += `&priority=${this.filterPriority}`;
                if (this.filterCategory) url += `&category=${this.filterCategory}`;
                if (this.searchQuery) url += `&search=${encodeURIComponent(this.searchQuery)}`;

                const res = await fetch(url, { headers: this.getAuthHeaders() });
                if (res.ok) {
                    const data = await res.json();
                    let list = data.tickets;

                    // Filter SLA client-side if selected
                    if (this.filterSla === 'breached') {
                        const now = new Date();
                        list = list.filter(t => t.sla_deadline && new Date(t.sla_deadline) < now && !['resolved', 'closed'].includes(t.status));
                    } else if (this.filterSla === 'risk') {
                        const now = new Date();
                        const twoHours = new Date(now.getTime() + 2 * 60 * 60 * 1000);
                        list = list.filter(t => t.sla_deadline && new Date(t.sla_deadline) >= now && new Date(t.sla_deadline) <= twoHours && !['resolved', 'closed'].includes(t.status));
                    }

                    this.tickets = list;
                }
            } catch (err) {
                console.error("Error loading tickets:", err);
            }
        },

        setQuickFilter(type) {
            this.selectedQuickFilter = type;
            this.filterStatus = '';
            this.filterPriority = '';
            this.filterSla = '';

            if (type === 'urgent') {
                this.filterPriority = 'urgent';
            } else if (type === 'risk') {
                this.filterSla = 'risk';
            } else if (type === 'breached') {
                this.filterSla = 'breached';
            } else if (type === 'resolved') {
                this.filterStatus = 'resolved';
            } else if (type === 'open') {
                this.filterStatus = 'open';
            }
            this.loadTickets();
        },

        getKanbanTickets(statusName) {
            return this.tickets.filter(t => t.status === statusName);
        },

        openIncidentReport(ticket) {
            this.selectedTicket = ticket;
            this.showIncidentReportModal = true;
        },

        closeIncidentReport() {
            this.showIncidentReportModal = false;
        },

        async openTicketDetails(ticketId) {
            try {
                const res = await fetch(`/api/v1/tickets/${ticketId}`, { headers: this.getAuthHeaders() });
                if (res.ok) {
                    this.selectedTicket = await res.json();
                    this.ticketDrawerOpen = true;
                    this.replyContent = '';
                    this.isInternalNote = false;
                    this.selectedTone = 'empathetic';
                    this.csatRating = 5;
                    this.csatFeedback = '';
                }
            } catch (err) {
                console.error("Error opening ticket details:", err);
            }
        },

        async createNewTicket() {
            if (!this.newTicket.title || !this.newTicket.description) {
                this.showToast('Please provide both title and description', 'error');
                return;
            }

            try {
                const payload = {
                    title: this.newTicket.title,
                    description: this.newTicket.description,
                    auto_ai_enrich: true
                };
                if (this.newTicket.category) {
                    payload.category = this.newTicket.category;
                }

                const res = await fetch('/api/v1/tickets', {
                    method: 'POST',
                    headers: this.getAuthHeaders(),
                    body: JSON.stringify(payload)
                });

                if (res.ok) {
                    const ticket = await res.json();
                    this.showToast(`Ticket ${ticket.ticket_number} created with AI auto-triage!`, 'success');
                    this.newTicket = { title: '', description: '', category: '' };
                    this.deflectionArticles = [];
                    this.deflectionMatchFound = false;
                    this.showNewTicketModal = false;
                    await this.loadTickets();
                    await this.loadAnalytics();
                    await this.openTicketDetails(ticket.id);
                } else {
                    const err = await res.json();
                    this.showToast(err.detail || 'Failed to create ticket', 'error');
                }
            } catch (err) {
                console.error("Create ticket error:", err);
            }
        },

        async updateTicketStatus(ticketId, newStatus) {
            try {
                const res = await fetch(`/api/v1/tickets/${ticketId}`, {
                    method: 'PATCH',
                    headers: this.getAuthHeaders(),
                    body: JSON.stringify({ status: newStatus })
                });
                if (res.ok) {
                    this.showToast(`Ticket status updated to ${newStatus}`, 'success');
                    await this.loadTickets();
                    await this.openTicketDetails(ticketId);
                    await this.loadAnalytics();
                }
            } catch (err) {
                console.error("Update status error:", err);
            }
        },

        async assignTicket(ticketId, agentId) {
            try {
                const res = await fetch(`/api/v1/tickets/${ticketId}/assign`, {
                    method: 'POST',
                    headers: this.getAuthHeaders(),
                    body: JSON.stringify({ assigned_to_id: agentId ? parseInt(agentId) : null })
                });
                if (res.ok) {
                    this.showToast(`Ticket assignment updated`, 'success');
                    await this.loadTickets();
                    await this.openTicketDetails(ticketId);
                }
            } catch (err) {
                console.error("Assign error:", err);
            }
        },

        async sendReply() {
            if (!this.replyContent.trim()) return;

            try {
                const res = await fetch(`/api/v1/tickets/${this.selectedTicket.id}/messages`, {
                    method: 'POST',
                    headers: this.getAuthHeaders(),
                    body: JSON.stringify({
                        content: this.replyContent.trim(),
                        is_internal_note: this.isInternalNote
                    })
                });
                if (res.ok) {
                    this.replyContent = '';
                    this.showToast('Message sent successfully', 'success');
                    await this.openTicketDetails(this.selectedTicket.id);
                }
            } catch (err) {
                console.error("Send reply error:", err);
            }
        },

        // Multi-Tone AI Studio
        async changeAiTone(tone) {
            this.selectedTone = tone;
            this.toneLoading = true;
            try {
                const res = await fetch(`/api/v1/tickets/${this.selectedTicket.id}/ai-tone-reply`, {
                    method: 'POST',
                    headers: this.getAuthHeaders(),
                    body: JSON.stringify({ tone: tone })
                });
                if (res.ok) {
                    const data = await res.json();
                    this.selectedTicket.ai_suggested_response = data.suggested_response;
                    this.replyContent = data.suggested_response;
                    this.showToast(`AI Response regenerated in ${tone.toUpperCase()} voice`, 'info');
                }
            } catch (e) {
                console.error("Tone change failed:", e);
            } finally {
                this.toneLoading = false;
            }
        },

        useSuggestedResponse() {
            if (this.selectedTicket && this.selectedTicket.ai_suggested_response) {
                this.replyContent = this.selectedTicket.ai_suggested_response;
                this.isInternalNote = false;
                this.showToast('AI response loaded into editor! You can customize or send directly.', 'info');
            }
        },

        // CSAT Submission
        async submitCsat() {
            if (!this.selectedTicket) return;
            this.csatSubmitting = true;
            try {
                const res = await fetch(`/api/v1/tickets/${this.selectedTicket.id}/csat`, {
                    method: 'POST',
                    headers: this.getAuthHeaders(),
                    body: JSON.stringify({
                        rating: this.csatRating,
                        feedback: this.csatFeedback
                    })
                });
                if (res.ok) {
                    this.showToast(`Thank you! CSAT rating of ${this.csatRating}⭐ submitted.`, 'success');
                    await this.openTicketDetails(this.selectedTicket.id);
                    await this.loadAnalytics();
                } else {
                    const err = await res.json();
                    this.showToast(err.detail || 'Failed to submit rating', 'error');
                }
            } catch (e) {
                console.error("CSAT error:", e);
            } finally {
                this.csatSubmitting = false;
            }
        },

        // Export to CSV
        exportCsv() {
            window.open('/api/v1/tickets/export/csv', '_blank');
        },

        // Incident Report
        printIncidentReport() {
            window.print();
        },

        async reanalyzeTicketAI(ticketId) {
            try {
                const res = await fetch(`/api/v1/tickets/${ticketId}/re-analyze-ai`, {
                    method: 'POST',
                    headers: this.getAuthHeaders()
                });
                if (res.ok) {
                    this.showToast('AI analysis re-computed successfully', 'success');
                    await this.openTicketDetails(ticketId);
                    await this.loadTickets();
                }
            } catch (err) {
                console.error("Re-analyze error:", err);
            }
        },

        // Agents
        async loadAgents() {
            try {
                const res = await fetch('/api/v1/users/agents', { headers: this.getAuthHeaders() });
                if (res.ok) {
                    this.agents = await res.json();
                }
            } catch (e) {}
        },

        // Analytics & Charts
        async loadAnalytics() {
            try {
                const res = await fetch('/api/v1/analytics/overview', { headers: this.getAuthHeaders() });
                if (res.ok) {
                    const data = await res.json();
                    this.metrics = data.metrics;
                    this.agentLeaderboard = data.agent_performance;
                    this.renderCharts(data);
                }
            } catch (err) {
                console.error("Analytics fetch error:", err);
            }
        },

        renderCharts(data) {
            if (typeof Chart === 'undefined') return;

            // Trend Chart
            const trendCtx = document.getElementById('trendChart');
            if (trendCtx) {
                if (window.myTrendChart) window.myTrendChart.destroy();
                window.myTrendChart = new Chart(trendCtx, {
                    type: 'line',
                    data: {
                        labels: data.trends.map(t => t.date),
                        datasets: [
                            {
                                label: 'Inbound Tickets',
                                data: data.trends.map(t => t.created),
                                borderColor: '#6366f1',
                                backgroundColor: 'rgba(99, 102, 241, 0.1)',
                                fill: true,
                                tension: 0.35,
                                borderWidth: 3
                            },
                            {
                                label: 'Resolved Tickets',
                                data: data.trends.map(t => t.resolved),
                                borderColor: '#10b981',
                                backgroundColor: 'rgba(16, 185, 129, 0.1)',
                                fill: true,
                                tension: 0.35,
                                borderWidth: 3
                            }
                        ]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { labels: { color: '#94a3b8' } } },
                        scales: {
                            y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } },
                            x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }
                        }
                    }
                });
            }

            // Category Doughnut Chart
            const catCtx = document.getElementById('categoryChart');
            if (catCtx) {
                if (window.myCatChart) window.myCatChart.destroy();
                const colors = ['#6366f1', '#ec4899', '#f59e0b', '#10b981', '#3b82f6', '#8b5cf6'];
                window.myCatChart = new Chart(catCtx, {
                    type: 'doughnut',
                    data: {
                        labels: data.category_distribution.map(c => c.category.replace('_', ' ').toUpperCase()),
                        datasets: [{
                            data: data.category_distribution.map(c => c.count),
                            backgroundColor: colors,
                            borderWidth: 0
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: { legend: { position: 'bottom', labels: { color: '#94a3b8', boxWidth: 12 } } },
                        cutout: '70%'
                    }
                });
            }
        },

        // AI Playground
        async runPlayground() {
            this.playgroundLoading = true;
            try {
                const res = await fetch('/api/v1/ai/analyze', {
                    method: 'POST',
                    headers: this.getAuthHeaders(),
                    body: JSON.stringify({
                        title: this.playgroundInput.title,
                        description: this.playgroundInput.description
                    })
                });
                if (res.ok) {
                    this.playgroundResult = await res.json();
                } else {
                    this.showToast('AI diagnostics error', 'error');
                }
            } catch (err) {
                console.error("Playground error:", err);
            } finally {
                this.playgroundLoading = false;
            }
        },

        // Toast notifications
        showToast(msg, type = 'info') {
            this.notificationMessage = msg;
            this.notificationType = type;
            setTimeout(() => {
                this.notificationMessage = '';
            }, 4000);
        }
    }));
});
