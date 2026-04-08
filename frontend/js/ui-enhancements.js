// InkSight - UI Enhancements

class InkSightUI {
    constructor() {
        this.streak = this.loadStreak();
        this.bookmarks = this.loadBookmarks();
        this.darkMode = this.loadDarkMode();
        this.achievements = this.loadAchievements();
        this.init();
    }

    init() {
        this.initDarkMode();
        this.initSearch();
        this.initFab();
        this.initBookmarks();
        this.updateStreakDisplay();
        this.renderAchievements();
        
        // Check if we're on a reader page to update progress
        if (document.getElementById('readingProgress')) {
            this.checkAndUpdateProgress();
        }
        
        // Set up escape key handler
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                this.closeAllPanels();
            }
        });
    }

    // ========== STREAK SYSTEM ==========
    loadStreak() {
        const saved = localStorage.getItem('inksight_streak');
        if (saved) {
            const streak = JSON.parse(saved);
            const lastDate = new Date(streak.lastDate);
            const today = new Date();
            const diffDays = Math.floor((today - lastDate) / (1000 * 60 * 60 * 24));
            
            if (diffDays === 1) {
                streak.count++;
            } else if (diffDays > 1) {
                streak.count = 0;
            }
            streak.lastDate = today.toISOString().split('T')[0];
            this.saveStreak(streak);
            return streak;
        }
        return { count: 0, lastDate: new Date().toISOString().split('T')[0] };
    }

    saveStreak(streak) {
        localStorage.setItem('inksight_streak', JSON.stringify(streak));
    }

    updateStreakDisplay() {
        const streakElement = document.getElementById('streakCount');
        if (streakElement) {
            streakElement.textContent = this.streak.count;
        }
    }

    incrementStreak() {
        this.streak.count++;
        this.streak.lastDate = new Date().toISOString().split('T')[0];
        this.saveStreak(this.streak);
        this.updateStreakDisplay();
        this.checkAchievements();
    }

    // ========== ACHIEVEMENT SYSTEM ==========
    loadAchievements() {
        const saved = localStorage.getItem('inksight_achievements');
        if (saved) return JSON.parse(saved);
        return {
            firstRead: false,
            weekWarrior: false,
            monthMaster: false,
            flashcardMaster: false,
            bookworm: false
        };
    }

    saveAchievements(achievements) {
        localStorage.setItem('inksight_achievements', JSON.stringify(achievements));
    }

    checkAchievements() {
        let newUnlocked = false;

        if (this.streak.count >= 7 && !this.achievements.weekWarrior) {
            this.achievements.weekWarrior = true;
            newUnlocked = true;
            this.showToast('🏆 Achievement Unlocked: Week Warrior! (7-day streak)', 4000);
        }
        if (this.streak.count >= 30 && !this.achievements.monthMaster) {
            this.achievements.monthMaster = true;
            newUnlocked = true;
            this.showToast('🏆 Achievement Unlocked: Month Master! (30-day streak)', 4000);
        }

        if (newUnlocked) {
            this.saveAchievements(this.achievements);
            this.renderAchievements();
        }
    }

    renderAchievements() {
        const container = document.getElementById('achievementContainer');
        if (!container) return;
        
        const badges = [
            { id: 'firstRead', name: 'First Steps', icon: '👣', desc: 'Read your first page' },
            { id: 'weekWarrior', name: 'Week Warrior', icon: '🔥', desc: '7-day reading streak' },
            { id: 'monthMaster', name: 'Month Master', icon: '🏆', desc: '30-day reading streak' },
            { id: 'flashcardMaster', name: 'Flashcard Master', icon: '📇', desc: 'Complete 100 flashcards' },
            { id: 'bookworm', name: 'Bookworm', icon: '📚', desc: 'Read 5 books' }
        ];

        container.innerHTML = badges.map(badge => `
            <div class="achievement-badge ${this.achievements[badge.id] ? 'unlocked' : 'locked'}">
                <span>${badge.icon}</span>
                <span>${badge.name}</span>
            </div>
        `).join('');
    }

    unlockFirstRead() {
        if (!this.achievements.firstRead) {
            this.achievements.firstRead = true;
            this.saveAchievements(this.achievements);
            this.renderAchievements();
            this.showToast('🏆 Achievement Unlocked: First Steps!', 3000);
        }
    }

    // ========== DARK MODE ==========
    initDarkMode() {
        if (this.darkMode) {
            document.body.classList.add('dark-mode');
        }
        
        const toggle = document.getElementById('themeToggle');
        if (toggle) {
            toggle.innerHTML = this.darkMode ? '<i class="fas fa-sun"></i>' : '<i class="fas fa-moon"></i>';
            toggle.onclick = () => this.toggleDarkMode();
        }
    }

    toggleDarkMode() {
        this.darkMode = !this.darkMode;
        document.body.classList.toggle('dark-mode');
        localStorage.setItem('inksight_darkmode', this.darkMode);
        
        const toggle = document.getElementById('themeToggle');
        if (toggle) {
            toggle.innerHTML = this.darkMode ? '<i class="fas fa-sun"></i>' : '<i class="fas fa-moon"></i>';
        }
        
        this.showToast(`${this.darkMode ? 'Dark' : 'Light'} mode activated`, 2000);
    }

    loadDarkMode() {
        const saved = localStorage.getItem('inksight_darkmode');
        return saved === 'true';
    }

    // ========== SEARCH ==========
    initSearch() {
        const searchInput = document.getElementById('globalSearch');
        const resultsDiv = document.getElementById('searchResults');
        
        if (!searchInput) return;
        
        let searchTimeout;
        searchInput.addEventListener('input', (e) => {
            clearTimeout(searchTimeout);
            const query = e.target.value.trim();
            if (query.length < 2) {
                resultsDiv.classList.remove('show');
                return;
            }
            
            searchTimeout = setTimeout(() => this.performSearch(query, resultsDiv), 300);
        });
        
        document.addEventListener('click', (e) => {
            if (!searchInput.contains(e.target) && !resultsDiv.contains(e.target)) {
                resultsDiv.classList.remove('show');
            }
        });
    }

    async performSearch(query, resultsDiv) {
        try {
            const response = await axios.get(`${window.API_BASE_URL || 'http://localhost:8000'}/books`);
            const books = response.data;
            const filtered = books.filter(b => 
                b.title.toLowerCase().includes(query.toLowerCase()) ||
                (b.author && b.author.toLowerCase().includes(query.toLowerCase()))
            ).slice(0, 5);
            
            if (filtered.length > 0) {
                resultsDiv.innerHTML = filtered.map(book => `
                    <div class="search-result-item" onclick="window.location.href='reader.html?book=${book.id}&page=1'">
                        <strong>${this.escapeHtml(book.title)}</strong>
                        <div style="font-size:0.7rem; color:var(--stone)">${book.author || 'Academic'} • ${book.total_pages} pages</div>
                    </div>
                `).join('');
                resultsDiv.classList.add('show');
            } else {
                resultsDiv.innerHTML = '<div class="search-result-item">No books found</div>';
                resultsDiv.classList.add('show');
            }
        } catch(e) {
            console.error('Search error:', e);
        }
    }

    // ========== FLOATING ACTION BUTTON ==========
    initFab() {
        const fab = document.getElementById('fab');
        const menu = document.getElementById('fabMenu');
        
        if (!fab) return;
        
        fab.onclick = (e) => {
            e.stopPropagation();
            menu.classList.toggle('open');
        };
        
        document.addEventListener('click', (e) => {
            if (!fab.contains(e.target) && !menu.contains(e.target)) {
                menu.classList.remove('open');
            }
        });
    }

    // ========== BOOKMARK SYSTEM ==========
    initBookmarks() {
        const bookmarkBtn = document.getElementById('bookmarkBtn');
        if (bookmarkBtn) {
            bookmarkBtn.onclick = () => this.toggleBookmark();
            this.checkCurrentBookmark();
        }
        
        this.renderBookmarks();
    }

    loadBookmarks() {
        const saved = localStorage.getItem('inksight_bookmarks');
        return saved ? JSON.parse(saved) : [];
    }

    saveBookmarks() {
        localStorage.setItem('inksight_bookmarks', JSON.stringify(this.bookmarks));
    }

    checkCurrentBookmark() {
        const urlParams = new URLSearchParams(window.location.search);
        const bookId = urlParams.get('book');
        const page = parseInt(urlParams.get('page') || '1');
        
        const isBookmarked = this.bookmarks.some(b => b.bookId === bookId && b.page === page);
        const btn = document.getElementById('bookmarkBtn');
        if (btn) {
            btn.innerHTML = isBookmarked ? '<i class="fas fa-bookmark"></i>' : '<i class="far fa-bookmark"></i>';
            btn.classList.toggle('active', isBookmarked);
        }
    }

    toggleBookmark() {
        const urlParams = new URLSearchParams(window.location.search);
        const bookId = urlParams.get('book');
        const page = parseInt(urlParams.get('page') || '1');
        const bookTitle = document.getElementById('bookTitle')?.innerText || 'Unknown Book';
        
        const existingIndex = this.bookmarks.findIndex(b => b.bookId === bookId && b.page === page);
        
        if (existingIndex !== -1) {
            this.bookmarks.splice(existingIndex, 1);
            this.showToast('Bookmark removed', 2000);
        } else {
            this.bookmarks.push({
                bookId,
                page,
                bookTitle,
                timestamp: new Date().toISOString(),
                note: ''
            });
            this.showToast('Page bookmarked!', 2000);
        }
        
        this.saveBookmarks();
        this.renderBookmarks();
        this.checkCurrentBookmark();
    }

    renderBookmarks() {
        const container = document.getElementById('bookmarksList');
        if (!container) return;
        
        if (this.bookmarks.length === 0) {
            container.innerHTML = '<div class="bookmark-item" style="text-align:center; color:var(--stone)">No bookmarks yet</div>';
            return;
        }
        
        container.innerHTML = this.bookmarks.slice().reverse().map(b => `
            <div class="bookmark-item" onclick="window.location.href='reader.html?book=${b.bookId}&page=${b.page}'">
                <div class="bookmark-page">📖 ${this.escapeHtml(b.bookTitle)} - Page ${b.page}</div>
                <div class="bookmark-note">${b.note || 'Bookmarked ' + new Date(b.timestamp).toLocaleDateString()}</div>
            </div>
        `).join('');
    }

    toggleBookmarksPanel() {
        const panel = document.getElementById('bookmarksPanel');
        if (panel) {
            panel.classList.toggle('open');
        }
    }

    // ========== READING PROGRESS ==========
    checkAndUpdateProgress() {
        const urlParams = new URLSearchParams(window.location.search);
        const bookId = urlParams.get('book');
        const currentPage = parseInt(urlParams.get('page') || '1');
        
        // Get total pages from somewhere 
        // This will be called after book loads
    }

    updateReadingProgress(bookId, currentPage, totalPages) {
        const progress = (currentPage / totalPages) * 100;
        const progressBar = document.getElementById('readingProgress');
        const progressText = document.getElementById('progressText');
        const pageCount = document.getElementById('pageCount');
        
        if (progressBar) {
            progressBar.style.width = `${progress}%`;
        }
        if (progressText) {
            progressText.textContent = `${Math.round(progress)}% complete`;
        }
        if (pageCount) {
            pageCount.textContent = `Page ${currentPage} of ${totalPages}`;
        }
        
        // Save progress
        const progressData = JSON.parse(localStorage.getItem('inksight_progress') || '{}');
        progressData[bookId] = { page: currentPage, timestamp: new Date().toISOString() };
        localStorage.setItem('inksight_progress', JSON.stringify(progressData));
        
        // Update streak on page read
        this.incrementStreak();
    }

    // ========== PANEL MANAGEMENT ==========
    closeAllPanels() {
        // Close flashcard panel
        const flashcardPanel = document.getElementById('flashcardPanel');
        if (flashcardPanel) {
            flashcardPanel.classList.remove('open');
        }
        
        // Close summary modal
        const summaryModal = document.getElementById('summaryModal');
        const modalOverlay = document.getElementById('modalOverlay');
        if (summaryModal) {
            summaryModal.classList.remove('open');
        }
        if (modalOverlay) {
            modalOverlay.classList.remove('open');
        }
        
        // Close bookmarks panel
        const bookmarksPanel = document.getElementById('bookmarksPanel');
        if (bookmarksPanel) {
            bookmarksPanel.classList.remove('open');
        }
        
        // Close detail panel (storygraph)
        const detailPanel = document.getElementById('detailPanel');
        if (detailPanel) {
            detailPanel.classList.remove('open');
        }
        
        // Close FAB menu
        const fabMenu = document.getElementById('fabMenu');
        if (fabMenu) {
            fabMenu.classList.remove('open');
        }
    }

    // ========== TOAST NOTIFICATIONS ==========
    showToast(message, duration = 3000) {
        const existing = document.querySelector('.toast');
        if (existing) existing.remove();
        
        const toast = document.createElement('div');
        toast.className = 'toast';
        toast.innerHTML = message;
        document.body.appendChild(toast);
        
        setTimeout(() => {
            toast.remove();
        }, duration);
    }

    // ========== STUDY SESSION ==========
    startStudySession(flashcards) {
        const modal = document.getElementById('studySessionModal');
        if (!modal) return;
        
        const stats = {
            total: flashcards.length,
            correct: 0,
            incorrect: 0
        };
        
        const content = document.getElementById('sessionContent');
        if (content) {
            content.innerHTML = `
                <div class="session-stats" style="display: flex; gap: 1rem; margin-bottom: 1rem;">
                    <div class="session-stat" style="flex:1; text-align:center">
                        <div class="session-stat-number" style="font-size:1.5rem; font-weight:700; color:var(--ruby)">${stats.total}</div>
                        <div style="font-size:0.7rem">Total Cards</div>
                    </div>
                    <div class="session-stat" style="flex:1; text-align:center">
                        <div class="session-stat-number" id="correctCount" style="font-size:1.5rem; font-weight:700; color:var(--success)">0</div>
                        <div style="font-size:0.7rem">Correct</div>
                    </div>
                    <div class="session-stat" style="flex:1; text-align:center">
                        <div class="session-stat-number" id="incorrectCount" style="font-size:1.5rem; font-weight:700; color:var(--error)">0</div>
                        <div style="font-size:0.7rem">Incorrect</div>
                    </div>
                </div>
                <div id="sessionFlashcardContainer"></div>
                <button class="btn btn-primary btn-full" onclick="ui.endStudySession()">End Session</button>
            `;
        }
        
        modal.classList.add('open');
        this.showToast(`Study session started! ${stats.total} flashcards`, 3000);
    }

    endStudySession() {
        const modal = document.getElementById('studySessionModal');
        if (modal) {
            modal.classList.remove('open');
        }
        this.showToast('Great work! Keep studying!', 3000);
    }

    // ========== UTILITIES ==========
    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Initialize UI enhancements
const ui = new InkSightUI();

// Make available globally
window.ui = ui;
window.API_BASE_URL = 'http://localhost:8000';

// Helper functions for reader page
function closeFlashcardPanel() {
    const panel = document.getElementById('flashcardPanel');
    if (panel) panel.classList.remove('open');
}

function openFlashcardPanel() {
    const panel = document.getElementById('flashcardPanel');
    if (panel) panel.classList.add('open');
    if (typeof generateFlashcards === 'function') generateFlashcards();
}

function closeSummary() {
    const modal = document.getElementById('summaryModal');
    const overlay = document.getElementById('modalOverlay');
    if (modal) modal.classList.remove('open');
    if (overlay) overlay.classList.remove('open');
}

function openSummary() {
    const modal = document.getElementById('summaryModal');
    const overlay = document.getElementById('modalOverlay');
    if (modal) modal.classList.add('open');
    if (overlay) overlay.classList.add('open');
}