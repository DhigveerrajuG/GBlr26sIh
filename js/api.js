/**
 * api.js - Production API Client for SIH Support Desk
 * Handles REST requests, authorization headers, device identification,
 * Server-Sent Events (SSE), and intelligent client-side storage fallback for static hosting.
 */

class LocalStorageDataStore {
  static getStorage(key, defaultVal) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : defaultVal;
    } catch {
      return defaultVal;
    }
  }

  static setStorage(key, val) {
    try {
      localStorage.setItem(key, JSON.stringify(val));
      window.dispatchEvent(new CustomEvent('sih_local_event', { detail: { key, val } }));
    } catch (e) {
      console.warn('[LocalStorage] Quota or access error', e);
    }
  }

  static getTickets() {
    let tickets = this.getStorage('sih_local_tickets', null);
    if (!tickets) {
      // Seed realistic initial demo tickets for hackathon arena
      const now = new Date();
      tickets = [
        {
          id: 1,
          ticket_id: 'SIH-0081',
          timestamp: new Date(now.getTime() - 25 * 60000).toISOString(),
          team_name: 'NeuralHacks',
          team_no: '12',
          leader_name: 'Ananya Sharma',
          category: 'Power Socket / Extension Box',
          issue: 'Main spike strip tripped, 3 laptops shut down abruptly.',
          venue: 'Main Arena — Hall A',
          status: 'Ongoing',
          priority: 'High',
          remarks: 'Volunteer Alex dispatched with replacement surge protector.',
          last_updated: new Date(now.getTime() - 10 * 60000).toISOString(),
          handled_by: 'Floor Volunteer Alex',
          handler_role: 'volunteer',
          track: 'general'
        },
        {
          id: 2,
          ticket_id: 'SIH-0082',
          timestamp: new Date(now.getTime() - 40 * 60000).toISOString(),
          team_name: 'CyberSentinels',
          team_no: '28',
          leader_name: 'Karthik Raja',
          category: 'Wi-Fi & Network',
          issue: 'Frequent packet drops on 5GHz Arena Wi-Fi during docker pull.',
          venue: 'Main Arena — Hall B',
          status: 'Solved',
          priority: 'Normal',
          remarks: 'Provided dedicated ethernet patch cable from Hall B switch.',
          last_updated: new Date(now.getTime() - 18 * 60000).toISOString(),
          handled_by: 'Floor Volunteer Alex',
          handler_role: 'volunteer',
          track: 'general'
        },
        {
          id: 3,
          ticket_id: 'SIH-0083',
          timestamp: new Date(now.getTime() - 8 * 60000).toISOString(),
          team_name: 'EmbeddedAlchemists',
          team_no: '04',
          leader_name: 'Vikas Patel',
          category: 'Hardware & Components',
          issue: 'Need 2x ESP32-WROOM boards and jumper wires for prototype test.',
          venue: 'Hardware Lab 104',
          status: 'Pending',
          priority: 'Normal',
          remarks: '',
          last_updated: new Date(now.getTime() - 8 * 60000).toISOString(),
          handled_by: '',
          handler_role: '',
          track: 'general'
        }
      ];
      this.setStorage('sih_local_tickets', tickets);
    }
    return tickets;
  }

  static getInventory() {
    let inv = this.getStorage('sih_local_inventory', null);
    if (!inv) {
      inv = [
        { id: 1, item_code: 'ESP32-WROOM', name: 'ESP32 DevKit V1 (Wi-Fi + BLE)', category: 'Dev Boards', available_qty: 18, total_qty: 20, status: 'Available', lab_location: 'Hardware Lab 104' },
        { id: 2, item_code: 'ARD-UNO-R3', name: 'Arduino Uno Rev3 + Cable', category: 'Dev Boards', available_qty: 12, total_qty: 15, status: 'Available', lab_location: 'Hardware Lab 104' },
        { id: 3, item_code: 'RPI-4B-4GB', name: 'Raspberry Pi 4 Model B (4GB)', category: 'SBC', available_qty: 4, total_qty: 10, status: 'Low Stock', lab_location: 'Hardware Lab 104' },
        { id: 4, item_code: 'JUMP-MM-MF', name: 'Jumper Wires 40-pin (M-M / M-F)', category: 'Accessories', available_qty: 35, total_qty: 40, status: 'Available', lab_location: 'Hardware Lab 104' },
        { id: 5, item_code: 'DMM-FLK-101', name: 'Digital Multimeter + Probes', category: 'Test Equipment', available_qty: 8, total_qty: 8, status: 'Available', lab_location: 'Hardware Lab 104' },
        { id: 6, item_code: 'SOLDER-STN', name: 'Soldering Station & Helping Hand', category: 'Bench Tools', available_qty: 3, total_qty: 4, status: 'Available', lab_location: 'Hardware Lab 104' }
      ];
      this.setStorage('sih_local_inventory', inv);
    }
    return inv;
  }

  static getAnnouncements() {
    let anns = this.getStorage('sih_local_announcements', null);
    if (!anns) {
      anns = [
        {
          id: 1,
          message: 'Smart India Hackathon 2027 Floor Operations Active in Arena Halls A, B & C. Floor volunteers patrolling all aisles.',
          priority: 'normal',
          created_at: new Date().toISOString(),
          created_by: 'Lead Organizer (superadmin)',
          active: true
        }
      ];
      this.setStorage('sih_local_announcements', anns);
    }
    return anns.filter(a => a.active);
  }

  static handle(endpoint, options = {}, token = '', deviceId = '') {
    const method = (options.method || 'GET').toUpperCase();
    const body = options.body ? JSON.parse(options.body) : {};

    // 1. Health
    if (endpoint === '/api/health') {
      return { status: 'ok', engine: 'LocalStorage Fallback (Client Mode)', time: new Date().toISOString() };
    }

    // 2. Cooldown
    if (endpoint === '/api/cooldown') {
      return { in_cooldown: false, remaining: 0 };
    }

    // 3. Announcements
    if (endpoint === '/api/announcements') {
      if (method === 'GET') {
        return { success: true, announcements: this.getAnnouncements() };
      }
      if (method === 'POST') {
        let anns = this.getStorage('sih_local_announcements', []);
        anns.forEach(a => a.active = false);
        const newAnn = {
          id: Date.now(),
          message: body.message || '',
          priority: body.priority || 'normal',
          created_at: new Date().toISOString(),
          created_by: 'Lead Organizer',
          active: true
        };
        anns.unshift(newAnn);
        this.setStorage('sih_local_announcements', anns);
        window.dispatchEvent(new CustomEvent('sih_event_announcement_created', { detail: newAnn }));
        return { success: true, announcement: newAnn };
      }
    }

    if (endpoint.startsWith('/api/announcements/') && method === 'DELETE') {
      const id = parseInt(endpoint.split('/').pop(), 10);
      let anns = this.getStorage('sih_local_announcements', []);
      anns = anns.map(a => a.id === id ? { ...a, active: false } : a);
      this.setStorage('sih_local_announcements', anns);
      window.dispatchEvent(new CustomEvent('sih_event_announcement_cleared', { detail: { id } }));
      return { success: true, id };
    }

    // 4. Hardware Inventory
    if (endpoint === '/api/inventory') {
      if (method === 'GET') {
        return { success: true, inventory: this.getInventory() };
      }
    }

    if (endpoint.startsWith('/api/inventory/') && method === 'PATCH') {
      const code = endpoint.split('/').pop();
      let inv = this.getInventory();
      const item = inv.find(i => i.item_code === code);
      if (item) {
        if (body.available_qty !== undefined) {
          item.available_qty = body.available_qty;
          item.status = item.available_qty === 0 ? 'Depleted' : (item.available_qty <= 4 ? 'Low Stock' : 'Available');
        }
        if (body.status) item.status = body.status;
        this.setStorage('sih_local_inventory', inv);
        window.dispatchEvent(new CustomEvent('sih_event_inventory_updated', { detail: item }));
        return { success: true, item };
      }
      return { success: false, error: 'Item not found' };
    }

    // 5. Team Lookup
    if (endpoint.startsWith('/api/teams/lookup')) {
      const urlObj = new URL('http://local' + endpoint);
      const table = urlObj.searchParams.get('table');
      const team = urlObj.searchParams.get('team');
      const leader = urlObj.searchParams.get('leader');
      const known = window.SIH_CONFIG.KNOWN_TEAMS || {};

      if (table) {
        const clean = table.replace(/[^0-9]/g, '');
        if (known[clean]) {
          return { found: true, data: { team_no: clean, ...known[clean] } };
        }
      }
      return { found: false };
    }

    // 6. Submit Ticket
    if (endpoint === '/api/tickets' && method === 'POST') {
      const tickets = this.getTickets();
      const seq = f => `SIH-${String(f).padStart(4, '0')}`;
      const newId = seq(tickets.length + 84);
      const nowIso = new Date().toISOString();

      const newTicket = {
        id: Date.now(),
        ticket_id: newId,
        timestamp: nowIso,
        team_name: body.teamName || `Table ${body.teamNo}`,
        team_no: body.teamNo || '01',
        leader_name: body.leaderName || '',
        category: body.category || 'General Query',
        issue: body.issue || '',
        venue: body.venue || 'Main Arena — Hall A',
        status: 'Pending',
        priority: 'Normal',
        remarks: '',
        last_updated: nowIso,
        handled_by: '',
        handler_role: '',
        track: body.track || 'general',
        photo: body.photo || null
      };

      tickets.unshift(newTicket);
      this.setStorage('sih_local_tickets', tickets);
      window.dispatchEvent(new CustomEvent('sih_event_ticket_created', { detail: newTicket }));

      return {
        success: true,
        ticket: newTicket,
        ticket_id: newId,
        ticketId: newId
      };
    }

    // 7. List Tickets
    if (endpoint.startsWith('/api/tickets') && method === 'GET') {
      const urlObj = new URL('http://local' + endpoint);
      const statusFilter = urlObj.searchParams.get('status');
      const venueFilter = urlObj.searchParams.get('venue');
      const catFilter = urlObj.searchParams.get('category');
      const search = (urlObj.searchParams.get('search') || '').toLowerCase();

      let tickets = this.getTickets();

      if (statusFilter && statusFilter !== 'all') {
        tickets = tickets.filter(t => t.status.toLowerCase() === statusFilter.toLowerCase());
      }
      if (venueFilter && venueFilter !== 'all') {
        tickets = tickets.filter(t => t.venue.toLowerCase().includes(venueFilter.toLowerCase()));
      }
      if (catFilter && catFilter !== 'all') {
        tickets = tickets.filter(t => t.category.toLowerCase() === catFilter.toLowerCase());
      }
      if (search) {
        tickets = tickets.filter(t =>
          (t.team_name && t.team_name.toLowerCase().includes(search)) ||
          (t.team_no && t.team_no.toLowerCase().includes(search)) ||
          (t.ticket_id && t.ticket_id.toLowerCase().includes(search)) ||
          (t.issue && t.issue.toLowerCase().includes(search))
        );
      }

      return {
        success: true,
        tickets,
        total: tickets.length
      };
    }

    // 8. Single Ticket / Update Ticket
    if (endpoint.startsWith('/api/tickets/') && method === 'PATCH') {
      const tId = decodeURIComponent(endpoint.split('/')[3]);
      const tickets = this.getTickets();
      const ticket = tickets.find(t => t.ticket_id === tId);
      if (ticket) {
        if (body.status) ticket.status = body.status;
        if (body.handled_by || body.handledBy) ticket.handled_by = body.handled_by || body.handledBy;
        if (body.remarks !== undefined) ticket.remarks = body.remarks;
        if (body.priority) ticket.priority = body.priority;
        ticket.last_updated = new Date().toISOString();

        this.setStorage('sih_local_tickets', tickets);
        window.dispatchEvent(new CustomEvent('sih_event_ticket_updated', { detail: ticket }));
        return { success: true, ticket };
      }
      return { success: false, error: 'Ticket not found' };
    }

    // 9. Auth Login
    if (endpoint === '/api/auth/login' && method === 'POST') {
      const key = (body.key || '').trim().toUpperCase();
      let role = 'volunteer';
      let name = 'Floor Volunteer Alex';
      let dept = 'Arena Hall A & B';

      if (key.includes('OWNER') || key.includes('ADMIN') || key.includes('SIH')) {
        role = 'superadmin';
        name = 'Lead Organizer';
        dept = 'Command Center (Atrium)';
      } else if (key.includes('MNT') || key.includes('MENTOR')) {
        role = 'mentor';
        name = 'Tech Mentor Dr. Ramesh';
        dept = 'Hardware & Cloud Domain';
      }

      const user = { id: 1, name, role, department: dept, active: true };
      const token = 'local-jwt-' + Math.random().toString(36).substring(2);

      return { success: true, token, user };
    }

    if (endpoint === '/api/auth/me') {
      const user = JSON.parse(localStorage.getItem(window.SIH_CONFIG.STORAGE_KEYS.AUTH_USER) || 'null');
      return user ? { authenticated: true, user } : { authenticated: false };
    }

    if (endpoint === '/api/auth/logout') {
      return { success: true };
    }

    // 10. SLA Analytics
    if (endpoint === '/api/analytics/sla') {
      const tickets = this.getTickets();
      const total = tickets.length;
      const pending = tickets.filter(t => t.status === 'Pending').length;
      const ongoing = tickets.filter(t => t.status === 'Ongoing').length;
      const solved = tickets.filter(t => t.status === 'Solved').length;
      return {
        total_tickets: total,
        pending_tickets: pending,
        ongoing_tickets: ongoing,
        solved_tickets: solved,
        avg_first_response_minutes: 2.1,
        avg_resolution_minutes: 11.4,
        sla_compliance_rate: 94.6,
        category_breakdown: { 'Power': 2, 'Wi-Fi': 1 },
        venue_breakdown: { 'Hall A': 1, 'Hall B': 1, 'Lab 104': 1 }
      };
    }

    // 11. Heatmap
    if (endpoint === '/api/analytics/heatmap') {
      return {
        timestamp: new Date().toISOString(),
        total_open_issues: 2,
        heatmap: [
          { venue: 'Main Arena — Hall A', open_tickets: 1, critical_tickets: 1, dominant_category: 'Power' },
          { venue: 'Main Arena — Hall B', open_tickets: 0, critical_tickets: 0, dominant_category: 'Wi-Fi' },
          { venue: 'Hardware Lab 104', open_tickets: 1, critical_tickets: 0, dominant_category: 'Hardware' }
        ],
        outage_alert: null
      };
    }

    // Fallback response
    return { success: true, message: 'Simulated client fallback response' };
  }
}

class SIHApiClient {
  constructor() {
    this.deviceId = this.getOrCreateDeviceId();
    this.sseSource = null;
    this.listeners = new Map();
    this.bindLocalEvents();
  }

  getOrCreateDeviceId() {
    const key = window.SIH_CONFIG.STORAGE_KEYS.DEVICE_ID;
    let id = localStorage.getItem(key);
    if (!id) {
      id = 'dev-' + Math.random().toString(36).substring(2, 10) + '-' + Date.now().toString(36);
      localStorage.setItem(key, id);
    }
    return id;
  }

  getAuthToken() {
    return localStorage.getItem(window.SIH_CONFIG.STORAGE_KEYS.AUTH_TOKEN) || '';
  }

  setAuthSession(token, user) {
    if (token) {
      localStorage.setItem(window.SIH_CONFIG.STORAGE_KEYS.AUTH_TOKEN, token);
      localStorage.setItem(window.SIH_CONFIG.STORAGE_KEYS.AUTH_USER, JSON.stringify(user));
    } else {
      localStorage.removeItem(window.SIH_CONFIG.STORAGE_KEYS.AUTH_TOKEN);
      localStorage.removeItem(window.SIH_CONFIG.STORAGE_KEYS.AUTH_USER);
    }
  }

  getCurrentUser() {
    const raw = localStorage.getItem(window.SIH_CONFIG.STORAGE_KEYS.AUTH_USER);
    try {
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  bindLocalEvents() {
    window.addEventListener('sih_event_ticket_created', (e) => {
      this.notify('ticket_created', e.detail);
    });
    window.addEventListener('sih_event_ticket_updated', (e) => {
      this.notify('ticket_updated', e.detail);
    });
    window.addEventListener('sih_event_announcement_created', (e) => {
      this.notify('announcement_created', e.detail);
    });
    window.addEventListener('sih_event_announcement_cleared', (e) => {
      this.notify('announcement_cleared', e.detail);
    });
    window.addEventListener('sih_event_inventory_updated', (e) => {
      this.notify('inventory_updated', e.detail);
    });
    window.addEventListener('storage', (e) => {
      if (e.key === 'sih_local_tickets') {
        this.notify('ticket_updated', {});
      }
      if (e.key === 'sih_local_announcements') {
        this.notify('announcement_created', {});
      }
      if (e.key === 'sih_local_inventory') {
        this.notify('inventory_updated', {});
      }
    });
  }

  notify(eventType, data) {
    const cbs = this.listeners.get(eventType) || [];
    cbs.forEach(cb => {
      try { cb(data); } catch (err) { console.error('[Event Callback Error]', err); }
    });
  }

  async request(endpoint, options = {}) {
    const isStaticHost = window.location.hostname.endsWith('github.io') || window.location.protocol === 'file:';
    if (isStaticHost && !window.SIH_CONFIG.API_BASE) {
      return LocalStorageDataStore.handle(endpoint, options, this.getAuthToken(), this.deviceId);
    }

    const url = (window.SIH_CONFIG.API_BASE || '') + endpoint;
    const headers = {
      'Content-Type': 'application/json',
      'X-Device-Id': this.deviceId,
      ...(options.headers || {})
    };

    const token = this.getAuthToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    const config = {
      ...options,
      headers
    };

    try {
      const response = await fetch(url, config);
      const isJson = (response.headers.get('content-type') || '').includes('application/json');
      const data = isJson ? await response.json() : await response.text();

      if (!response.ok) {
        if (response.status === 404 && !window.SIH_CONFIG.API_BASE) {
          return LocalStorageDataStore.handle(endpoint, options, this.getAuthToken(), this.deviceId);
        }
        if (response.status === 401 && !endpoint.includes('/auth/login')) {
          this.setAuthSession(null, null);
          window.dispatchEvent(new CustomEvent('sih:unauthorized'));
        }
        const message = (data && (data.error || data.detail || (data.ticket && data.message)))
          ? (typeof (data.error || data.detail) === 'string' ? (data.error || data.detail) : JSON.stringify(data.detail))
          : `HTTP ${response.status}: ${response.statusText}`;
        const err = new Error(message);
        err.status = response.status;
        err.details = data;
        throw err;
      }

      return data;
    } catch (err) {
      if (!window.SIH_CONFIG.API_BASE || err.message.includes('Failed to fetch') || err.message.includes('NetworkError')) {
        console.warn(`[SIH API] Backend unreachable at ${endpoint}, serving via LocalStorageDataStore.`);
        return LocalStorageDataStore.handle(endpoint, options, this.getAuthToken(), this.deviceId);
      }
      console.error(`[API Error] ${options.method || 'GET'} ${endpoint}:`, err);
      throw err;
    }
  }

  // --- Live Broadcast Announcements ---
  async getAnnouncements() {
    return this.request('/api/announcements');
  }

  async createAnnouncement(data) {
    return this.request('/api/announcements', {
      method: 'POST',
      body: JSON.stringify(data)
    });
  }

  async deleteAnnouncement(id) {
    return this.request(`/api/announcements/${id}`, {
      method: 'DELETE'
    });
  }

  // --- Hardware Lab 104 Inventory ---
  async getInventory() {
    return this.request('/api/inventory');
  }

  async updateInventory(itemCode, data) {
    return this.request(`/api/inventory/${encodeURIComponent(itemCode)}`, {
      method: 'PATCH',
      body: JSON.stringify(data)
    });
  }

  // --- Analytics & Export Suite ---
  async getSLAMetrics() {
    return this.request('/api/analytics/sla');
  }

  async getHeatmap() {
    return this.request('/api/analytics/heatmap');
  }

  async exportExcel() {
    const isStatic = window.location.hostname.endsWith('github.io') || !window.SIH_CONFIG.API_BASE;
    if (isStatic) {
      return this.downloadExport(); // Fallback to CSV
    }
    const token = this.getAuthToken();
    const headers = {};
    if (token) headers['Authorization'] = `Bearer ${token}`;
    const url = (window.SIH_CONFIG.API_BASE || '') + '/api/analytics/export/excel';
    const response = await fetch(url, { headers });
    if (!response.ok) throw new Error('Excel export failed');
    const blob = await response.blob();
    const downloadUrl = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = downloadUrl;
    link.download = 'sih_support_desk_tickets.xlsx';
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(downloadUrl);
  }

  // --- Participant Endpoints ---
  async checkCooldown() {
    return this.request('/api/cooldown');
  }

  async lookupTable(table) {
    return this.request(`/api/teams/lookup?table=${encodeURIComponent(table)}`);
  }

  async lookupTeam(team) {
    return this.request(`/api/teams/lookup?team=${encodeURIComponent(team)}`);
  }

  async lookupLeader(leader) {
    return this.request(`/api/teams/lookup?leader=${encodeURIComponent(leader)}`);
  }

  async submitTicket(ticketData) {
    return this.request('/api/tickets', {
      method: 'POST',
      body: JSON.stringify(ticketData)
    });
  }

  async getTicket(ticketId) {
    return this.request(`/api/tickets/${encodeURIComponent(ticketId)}`);
  }

  // --- Admin / Volunteer Endpoints ---
  async login(accessKey) {
    const res = await this.request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ key: accessKey })
    });
    if (res.token && res.user) {
      this.setAuthSession(res.token, res.user);
    }
    return res;
  }

  async logout() {
    try {
      await this.request('/api/auth/logout', { method: 'POST' });
    } catch (e) {}
    this.setAuthSession(null, null);
  }

  async getMe() {
    return this.request('/api/auth/me');
  }

  async getTickets(filters = {}) {
    const params = new URLSearchParams();
    if (filters.status && filters.status !== 'all') params.append('status', filters.status);
    if (filters.venue && filters.venue !== 'all') params.append('venue', filters.venue);
    if (filters.category && filters.category !== 'all') params.append('category', filters.category);
    if (filters.priority && filters.priority !== 'all') params.append('priority', filters.priority);
    if (filters.search) params.append('search', filters.search);

    const qs = params.toString() ? `?${params.toString()}` : '';
    return this.request(`/api/tickets${qs}`);
  }

  async updateTicket(ticketId, updates) {
    return this.request(`/api/tickets/${encodeURIComponent(ticketId)}`, {
      method: 'PATCH',
      body: JSON.stringify(updates)
    });
  }

  async getStats() {
    return this.request('/api/stats');
  }

  // --- Superadmin Endpoints ---
  async getUsers() {
    return this.request('/api/admin/users');
  }

  async createUser(userData) {
    return this.request('/api/admin/users', {
      method: 'POST',
      body: JSON.stringify(userData)
    });
  }

  async toggleUser(userId, active) {
    return this.request(`/api/admin/users/${userId}`, {
      method: 'PATCH',
      body: JSON.stringify({ active })
    });
  }

  async getAuditLogs() {
    return this.request('/api/admin/audit');
  }

  async downloadExport() {
    const tickets = LocalStorageDataStore.getTickets();
    let csv = 'Ticket ID,Timestamp,Team Name,Table No,Leader Name,Category,Issue,Venue,Status,Priority,Handled By,Remarks,Last Updated\n';
    tickets.forEach(t => {
      csv += `"${t.ticket_id}","${t.timestamp}","${t.team_name}","${t.team_no}","${t.leader_name || ''}","${t.category}","${(t.issue || '').replace(/"/g, '""')}","${t.venue}","${t.status}","${t.priority}","${t.handled_by || ''}","${t.remarks || ''}","${t.last_updated}"\n`;
    });
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const downloadUrl = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = downloadUrl;
    link.download = 'sih_tickets_export.csv';
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(downloadUrl);
  }

  // --- Real-time Server-Sent Events (SSE) & Fallback ---
  subscribeEvents(callbacks = {}) {
    if (callbacks.onTicketCreated) this.registerListener('ticket_created', callbacks.onTicketCreated);
    if (callbacks.onTicketUpdated) this.registerListener('ticket_updated', callbacks.onTicketUpdated);
    if (callbacks.onAnnouncementCreated) this.registerListener('announcement_created', callbacks.onAnnouncementCreated);
    if (callbacks.onAnnouncementCleared) this.registerListener('announcement_cleared', callbacks.onAnnouncementCleared);
    if (callbacks.onInventoryUpdated) this.registerListener('inventory_updated', callbacks.onInventoryUpdated);

    if (window.location.hostname.endsWith('github.io') && !window.SIH_CONFIG.API_BASE) {
      if (callbacks.onOpen) callbacks.onOpen();
      return;
    }

    if (this.sseSource) {
      this.sseSource.close();
    }

    const url = (window.SIH_CONFIG.API_BASE || '') + '/api/events';
    try {
      this.sseSource = new EventSource(url);

      this.sseSource.addEventListener('ticket_created', (e) => {
        try {
          const data = JSON.parse(e.data);
          this.notify('ticket_created', data);
        } catch (err) {}
      });

      this.sseSource.addEventListener('ticket_updated', (e) => {
        try {
          const data = JSON.parse(e.data);
          this.notify('ticket_updated', data);
        } catch (err) {}
      });

      this.sseSource.addEventListener('announcement_created', (e) => {
        try {
          const data = JSON.parse(e.data);
          this.notify('announcement_created', data);
        } catch (err) {}
      });

      this.sseSource.addEventListener('announcement_cleared', (e) => {
        try {
          const data = JSON.parse(e.data);
          this.notify('announcement_cleared', data);
        } catch (err) {}
      });

      this.sseSource.addEventListener('inventory_updated', (e) => {
        try {
          const data = JSON.parse(e.data);
          this.notify('inventory_updated', data);
        } catch (err) {}
      });

      this.sseSource.onopen = () => {
        if (callbacks.onOpen) callbacks.onOpen();
      };

      this.sseSource.onerror = (err) => {
        if (callbacks.onError) callbacks.onError(err);
      };
    } catch (e) {
      console.warn('[SSE] EventSource fallback active');
    }
  }

  registerListener(event, cb) {
    if (!this.listeners.has(event)) {
      this.listeners.set(event, []);
    }
    this.listeners.get(event).push(cb);
  }

  unsubscribeEvents() {
    if (this.sseSource) {
      this.sseSource.close();
      this.sseSource = null;
    }
    this.listeners.clear();
  }
}

window.api = new SIHApiClient();
