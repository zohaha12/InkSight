
const API_BASE_URL = 'http://localhost:8000';

class InkSightApp {
    constructor() {
        this.currentUser = null;
        this.currentBook = null;
        this.currentPage = 1;
        this.init();
    }

    init() {
        // Check for saved session
        this.checkSession();
        
        // Setup navbar scroll effect
        window.addEventListener('scroll', () => {
            const navbar = document.getElementById('navbar');
            if (window.scrollY > 50) {
                navbar.classList.add('scrolled');
            } else {
                navbar.classList.remove('scrolled');
            }
        });

        // Close modals on escape
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') this.closeModals();
        });

        // Close modals on overlay click
        document.querySelectorAll('.modal-overlay').forEach(modal => {
            modal.addEventListener('click', (e) => {
                if (e.target === modal) this.closeModals();
            });
        });
    }

    // ============ AUTHENTICATION ============

    checkSession() {
        const savedUser = localStorage.getItem('inksight_user');
        if (savedUser) {
            this.currentUser = JSON.parse(savedUser);
            this.showDashboard();
        }
    }

    showLogin() {
        this.closeModals();
        document.getElementById('loginModal').classList.add('active');
    }

    showSignup() {
        this.closeModals();
        document.getElementById('signupModal').classList.add('active');
    }

    closeModals() {
        document.querySelectorAll('.modal-overlay').forEach(modal => {
            modal.classList.remove('active');
        });
    }

    async handleLogin(e) {
        e.preventDefault();
        const form = e.target;
        const email = form.querySelector('input[type="email"]').value;
        
        // Simulate login 
        this.currentUser = {
            id: 'user_' + Date.now(),
            name: email.split('@')[0],
            email: email,
            joined: new Date().toISOString(),
            stats: {
                booksRead: 3,
                pagesRead: 247,
                avgScore: 85,
                streak: 5
            },
            recentBooks: ['thinkjava2', 'introduction_to_python'],
            achievements: ['first_read', 'week_streak']
        };

        localStorage.setItem('inksight_user', JSON.stringify(this.currentUser));
        this.closeModals();
        this.showDashboard();
    }

    async handleSignup(e) {
        e.preventDefault();
        const form = e.target;
        const name = form.querySelector('input[type="text"]').value;
        const email = form.querySelector('input[type="email"]').value;
        
        // Simulate signup
        this.currentUser = {
            id: 'user_' + Date.now(),
            name: name,
            email: email,
            joined: new Date().toISOString(),
            stats: {
                booksRead: 0,
                pagesRead: 0,
                avgScore: 0,
                streak: 0
            },
            recentBooks: [],
            achievements: []
        };

        localStorage.setItem('inksight_user', JSON.stringify(this.currentUser));
        this.closeModals();
        this.showDashboard();
    }

    socialLogin(provider) {
        // Simulate social login
        this.currentUser = {
            id: 'user_' + Date.now(),
            name: provider + '_user',
            email: 'user@example.com',
            joined: new Date().toISOString(),
            stats: {
                booksRead: 1,
                pagesRead: 42,
                avgScore: 90,
                streak: 2
            },
            recentBooks: ['thinkjava2'],
            achievements: ['early_adopter']
        };

        localStorage.setItem('inksight_user', JSON.stringify(this.currentUser));
        this.closeModals();
        this.showDashboard();
    }

    logout() {
        this.currentUser = null;
        localStorage.removeItem('inksight_user');
        this.showLanding();
    }

    // ============ NAVIGATION ============

    showLanding() {
        document.getElementById('landingPage').style.display = 'block';
        document.getElementById('dashboard').classList.remove('active');
        document.getElementById('content')?.remove(); // Remove reader if exists
        
        // Update nav for logged out state
        document.getElementById('navActions').innerHTML = `
            <button class="btn btn-secondary btn-sm" onclick="app.showLogin()">Log In</button>
            <button class="btn btn-primary btn-sm" onclick="app.showSignup()">Get Started</button>
        `;
        
        window.scrollTo(0, 0);
    }

    showDashboard() {
        if (!this.currentUser) {
            this.showLogin();
            return;
        }

        document.getElementById('landingPage').style.display = 'none';
        document.getElementById('dashboard').classList.add('active');
        
        // Update welcome message
        document.getElementById('welcomeMessage').textContent = 
            `Welcome back, ${this.currentUser.name}!`;
        
        // Update stats
        document.getElementById('statBooks').textContent = this.currentUser.stats.booksRead;
        document.getElementById('statPages').textContent = this.currentUser.stats.pagesRead;
        document.getElementById('statScore').textContent = this.currentUser.stats.avgScore + '%';
        
        // Update nav for logged in state
        document.getElementById('navActions').innerHTML = `
            <button class="btn btn-secondary btn-sm" onclick="app.showDashboard()">
                <i class="fas fa-user"></i> ${this.currentUser.name}
            </button>
        `;
        
        // Show overview by default
        this.showDashboardSection('overview');
    }

    showDashboardSection(section) {
        const content = document.getElementById('dashboardContent');
        
        // Update active menu item
        document.querySelectorAll('.sidebar-menu a').forEach(link => {
            link.classList.remove('active');
        });
        event?.target?.classList.add('active');

        switch(section) {
            case 'overview':
                content.innerHTML = this.renderOverview();
                break;
            case 'library':
                this.loadLibrary();
                return; 
            case 'reading':
                content.innerHTML = this.renderContinueReading();
                break;
            case 'flashcards':
                content.innerHTML = this.renderFlashcards();
                break;
            case 'stats':
                content.innerHTML = this.renderStatistics();
                break;
            case 'achievements':
                content.innerHTML = this.renderAchievements();
                break;
            case 'settings':
                content.innerHTML = this.renderSettings();
                break;
            default:
                content.innerHTML = this.renderOverview();
        }
    }

    // ============ DASHBOARD SECTIONS ============

    renderOverview() {
        return `
            <h2 style="margin-bottom: 1.5rem; color: var(--primary-900);">Overview</h2>
            
            <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 1.5rem; margin-bottom: 2rem;">
                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 1.5rem; border-radius: 12px;">
                    <h3 style="margin-bottom: 0.5rem;"> Continue Reading</h3>
                    <p style="opacity: 0.9; margin-bottom: 1rem;">Pick up where you left off</p>
                    <button class="btn btn-accent" onclick="app.showDashboardSection('reading')">
                        Resume Reading
                    </button>
                </div>
                
                <div style="background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); color: white; padding: 1.5rem; border-radius: 12px;">
                    <h3 style="margin-bottom: 0.5rem;"> Daily Goal</h3>
                    <p style="opacity: 0.9; margin-bottom: 1rem;">Read 20 pages today</p>
                    <div style="background: rgba(255,255,255,0.3); height: 8px; border-radius: 4px; overflow: hidden;">
                        <div style="width: 60%; height: 100%; background: white;"></div>
                    </div>
                    <p style="margin-top: 0.5rem; font-size: 0.875rem;">12 / 20 pages</p>
                </div>
            </div>

            <h3 style="margin-bottom: 1rem; color: var(--primary-900);">Recent Activity</h3>
            <div style="background: var(--bg-secondary); padding: 1.5rem; border-radius: 12px;">
                ${this.currentUser.recentBooks.length > 0 ? `
                    <ul style="list-style: none;">
                        <li style="padding: 0.75rem 0; border-bottom: 1px solid var(--bg-tertiary);">
                            <i class="fas fa-check-circle" style="color: var(--success-500); margin-right: 0.5rem;"></i>
                            Completed Chapter 3 of "Think Java"
                        </li>
                        <li style="padding: 0.75rem 0; border-bottom: 1px solid var(--bg-tertiary);">
                            <i class="fas fa-brain" style="color: var(--accent-500); margin-right: 0.5rem;"></i>
                            Generated 5 flashcards for "Python Basics"
                        </li>
                        <li style="padding: 0.75rem 0;">
                            <i class="fas fa-trophy" style="color: #fbbf24; margin-right: 0.5rem;"></i>
                            Achieved "Week Streak" badge
                        </li>
                    </ul>
                ` : '<p style="color: var(--text-muted);">No recent activity. Start reading!</p>'}
            </div>
        `;
    }

    renderContinueReading() {
        return `
            <h2 style="margin-bottom: 1.5rem; color: var(--primary-900);">Continue Reading</h2>
            <div style="display: grid; gap: 1rem;">
                <div style="background: var(--bg-secondary); padding: 1.5rem; border-radius: 12px; display: flex; gap: 1.5rem; align-items: center;">
                    <div style="width: 80px; height: 100px; background: var(--primary-800); border-radius: 8px; display: flex; align-items: center; justify-content: center; color: white; font-size: 2rem;">
                        <i class="fas fa-book"></i>
                    </div>
                    <div style="flex: 1;">
                        <h3>Think Java 2nd Edition</h3>
                        <p style="color: var(--text-secondary); margin-bottom: 0.5rem;">Currently on page 42 of 366</p>
                        <div style="background: var(--bg-tertiary); height: 6px; border-radius: 3px; overflow: hidden;">
                            <div style="width: 11%; height: 100%; background: var(--accent-500);"></div>
                        </div>
                    </div>
                    <button class="btn btn-primary" onclick="app.openBook('thinkjava2', 42)">
                        Continue
                    </button>
                </div>
            </div>
        `;
    }

    renderFlashcards() {
        return `
            <h2 style="margin-bottom: 1.5rem; color: var(--primary-900);">My Flashcards</h2>
            <div style="text-align: center; padding: 3rem; background: var(--bg-secondary); border-radius: 12px;">
                <i class="fas fa-clone" style="font-size: 3rem; color: var(--accent-500); margin-bottom: 1rem;"></i>
                <h3>Study with Flashcards</h3>
                <p style="color: var(--text-secondary); margin-bottom: 1.5rem;">Generate flashcards from any chapter to test your knowledge</p>
                <button class="btn btn-primary" onclick="app.showDashboardSection('library')">
                    Browse Books to Create Flashcards
                </button>
            </div>
        `;
    }

    renderStatistics() {
        return `
            <h2 style="margin-bottom: 1.5rem; color: var(--primary-900);">Your Statistics</h2>
            <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem; margin-bottom: 2rem;">
                <div style="background: var(--bg-secondary); padding: 1.5rem; border-radius: 12px; text-align: center;">
                    <div style="font-size: 2rem; font-weight: 700; color: var(--accent-500);">${this.currentUser.stats.booksRead}</div>
                    <div style="color: var(--text-secondary); font-size: 0.875rem;">Books Completed</div>
                </div>
                <div style="background: var(--bg-secondary); padding: 1.5rem; border-radius: 12px; text-align: center;">
                    <div style="font-size: 2rem; font-weight: 700; color: var(--accent-500);">${this.currentUser.stats.pagesRead}</div>
                    <div style="color: var(--text-secondary); font-size: 0.875rem;">Pages Read</div>
                </div>
                <div style="background: var(--bg-secondary); padding: 1.5rem; border-radius: 12px; text-align: center;">
                    <div style="font-size: 2rem; font-weight: 700; color: var(--accent-500);">${this.currentUser.stats.streak}</div>
                    <div style="color: var(--text-secondary); font-size: 0.875rem;">Day Streak</div>
                </div>
                <div style="background: var(--bg-secondary); padding: 1.5rem; border-radius: 12px; text-align: center;">
                    <div style="font-size: 2rem; font-weight: 700; color: var(--accent-500);">${this.currentUser.stats.avgScore}%</div>
                    <div style="color: var(--text-secondary); font-size: 0.875rem;">Avg. Quiz Score</div>
                </div>
            </div>
            
            <h3 style="margin-bottom: 1rem;">Reading Activity (Last 7 Days)</h3>
            <div style="background: var(--bg-secondary); padding: 2rem; border-radius: 12px; height: 200px; display: flex; align-items: flex-end; justify-content: space-around;">
                ${['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((day, i) => {
                    const height = [40, 65, 30, 80, 55, 90, 45][i];
                    return `
                        <div style="text-align: center;">
                            <div style="width: 40px; height: ${height * 1.5}px; background: var(--accent-500); border-radius: 4px 4px 0 0; opacity: ${i === 5 ? 1 : 0.6};"></div>
                            <div style="margin-top: 0.5rem; font-size: 0.75rem; color: var(--text-secondary);">${day}</div>
                        </div>
                    `;
                }).join('')}
            </div>
        `;
    }

    renderAchievements() {
        const achievements = [
            { id: 'first_read', name: 'First Steps', desc: 'Read your first page', icon: '👣', unlocked: true },
            { id: 'week_streak', name: 'On Fire', desc: '7-day reading streak', icon: '🔥', unlocked: true },
            { id: 'bookworm', name: 'Bookworm', desc: 'Read 5 books', icon: '📚', unlocked: false },
            { id: 'master', name: 'Master Student', desc: 'Score 100% on 10 quizzes', icon: '🎓', unlocked: false },
        ];

        return `
            <h2 style="margin-bottom: 1.5rem; color: var(--primary-900);">Achievements</h2>
            <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 1rem;">
                ${achievements.map(ach => `
                    <div style="background: ${ach.unlocked ? 'var(--success-100)' : 'var(--bg-secondary)'}; 
                                padding: 1.5rem; border-radius: 12px; 
                                opacity: ${ach.unlocked ? 1 : 0.6};
                                border: 2px solid ${ach.unlocked ? 'var(--success-500)' : 'transparent'};">
                        <div style="font-size: 2.5rem; margin-bottom: 0.5rem;">${ach.icon}</div>
                        <h3 style="margin-bottom: 0.25rem;">${ach.name}</h3>
                        <p style="color: var(--text-secondary); font-size: 0.875rem;">${ach.desc}</p>
                        ${ach.unlocked ? '<span style="color: var(--success-500); font-size: 0.75rem; font-weight: 600;">✓ UNLOCKED</span>' : ''}
                    </div>
                `).join('')}
            </div>
        `;
    }

    renderSettings() {
        return `
            <h2 style="margin-bottom: 1.5rem; color: var(--primary-900);">Settings</h2>
            <div style="background: var(--bg-secondary); padding: 1.5rem; border-radius: 12px; margin-bottom: 1rem;">
                <h3 style="margin-bottom: 1rem;">Profile</h3>
                <div class="form-group" style="margin-bottom: 1rem;">
                    <label>Display Name</label>
                    <input type="text" class="form-input" value="${this.currentUser.name}" style="background: white;">
                </div>
                <div class="form-group" style="margin-bottom: 1rem;">
                    <label>Email</label>
                    <input type="email" class="form-input" value="${this.currentUser.email}" disabled style="background: var(--bg-tertiary);">
                </div>
                <button class="btn btn-primary">Save Changes</button>
            </div>
            
            <div style="background: var(--bg-secondary); padding: 1.5rem; border-radius: 12px;">
                <h3 style="margin-bottom: 1rem;">Reading Preferences</h3>
                <div class="form-group" style="margin-bottom: 1rem;">
                    <label>Default Summary Level</label>
                    <select class="form-input" style="background: white;">
                        <option>High School</option>
                        <option selected>University</option>
                        <option>Graduate</option>
                    </select>
                </div>
                <div class="form-group" style="margin-bottom: 1rem;">
                    <label>Daily Reading Goal (pages)</label>
                    <input type="number" class="form-input" value="20" style="background: white;">
                </div>
                <button class="btn btn-primary">Save Preferences</button>
            </div>
        `;
    }

    // ============ LIBRARY & READER ============

    async loadLibrary() {
        // Hide dashboard, show library in main area
        const content = document.getElementById('dashboardContent');
        content.innerHTML = '<p>Loading library...</p>';
        
        try {
            const response = await axios.get(`${API_BASE_URL}/books`);
            const books = response.data;
            
            content.innerHTML = `
                <h2 style="margin-bottom: 1.5rem; color: var(--primary-900);">Library</h2>
                <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 1.5rem;">
                    ${books.map(book => `
                        <div style="background: var(--bg-secondary); border-radius: 12px; padding: 1.5rem; cursor: pointer; transition: transform 0.2s;" 
                             onmouseover="this.style.transform='translateY(-5px)'" 
                             onmouseout="this.style.transform='translateY(0)'"
                             onclick="app.openBook('${book.id}', 1)">
                            <div style="width: 100%; height: 150px; background: linear-gradient(135deg, var(--primary-800), var(--primary-600)); 
                                        border-radius: 8px; display: flex; align-items: center; justify-content: center; color: white; font-size: 3rem; margin-bottom: 1rem;">
                                <i class="fas fa-book"></i>
                            </div>
                            <h3 style="margin-bottom: 0.5rem; font-size: 1.1rem;">${book.title}</h3>
                            <p style="color: var(--text-secondary); font-size: 0.875rem; margin-bottom: 0.5rem;">${book.author}</p>
                            <div style="display: flex; gap: 0.5rem;">
                                <span style="background: var(--accent-100); color: var(--accent-500); padding: 2px 8px; border-radius: 12px; font-size: 0.75rem;">${book.subject_area}</span>
                                <span style="background: var(--bg-tertiary); color: var(--text-secondary); padding: 2px 8px; border-radius: 12px; font-size: 0.75rem;">${book.total_pages} pages</span>
                            </div>
                        </div>
                    `).join('')}
                </div>
            `;
        } catch (error) {
            content.innerHTML = '<p style="color: red;">Failed to load library. Is the backend running?</p>';
        }
    }

    async openBook(bookId, pageNum) {
        // Switch to reader view (simplified for now)
        document.getElementById('dashboard').style.display = 'none';
        
        const readerDiv = document.createElement('div');
        readerDiv.id = 'readerView';
        readerDiv.innerHTML = `
            <div style="position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: white; z-index: 3000;">
                <div style="background: var(--primary-900); color: white; padding: 1rem 2rem; display: flex; justify-content: space-between; align-items: center;">
                    <button onclick="app.closeReader()" style="background: none; border: none; color: white; cursor: pointer; font-size: 1.2rem;">
                        <i class="fas fa-arrow-left"></i> Back to Dashboard
                    </button>
                    <span>Page ${pageNum}</span>
                </div>
                <div style="padding: 2rem; max-width: 800px; margin: 0 auto; height: calc(100vh - 60px); overflow-y: auto;">
                    <p>Loading page content...</p>
                </div>
            </div>
        `;
        document.body.appendChild(readerDiv);
        
        // Load actual content
        try {
            const response = await axios.get(`${API_BASE_URL}/books/${bookId}/pages/${pageNum}`);
            const page = response.data;
            
            readerDiv.querySelector('div > div:last-child').innerHTML = `
                <h1 style="font-family: 'Playfair Display', serif; margin-bottom: 2rem;">${page.book_title}</h1>
                ${page.chapter_title ? `<h2 style="color: var(--text-secondary); margin-bottom: 2rem;">${page.chapter_title}</h2>` : ''}
                <div style="font-family: 'Georgia', serif; font-size: 1.1rem; line-height: 1.8; color: var(--text-primary);">
                    ${page.content.replace(/\n/g, '<br>')}
                </div>
                <div style="margin-top: 3rem; padding-top: 2rem; border-top: 1px solid var(--bg-tertiary); display: flex; justify-content: space-between;">
                    <button class="btn btn-secondary" ${!page.prev_page ? 'disabled' : ''} onclick="app.openBook('${bookId}', ${page.prev_page || 1})">
                        ← Previous
                    </button>
                    <button class="btn btn-primary" onclick="app.generateSummary('${bookId}', ${pageNum})">
                        <i class="fas fa-brain"></i> Summarize
                    </button>
                    <button class="btn btn-secondary" ${!page.next_page ? 'disabled' : ''} onclick="app.openBook('${bookId}', ${page.next_page || pageNum})">
                        Next →
                    </button>
                </div>
            `;
        } catch (error) {
            readerDiv.querySelector('div > div:last-child').innerHTML = `
                <p style="color: red;">Failed to load page. Please try again.</p>
                <button class="btn btn-primary" onclick="app.closeReader()">Go Back</button>
            `;
        }
    }

    closeReader() {
        document.getElementById('readerView')?.remove();
        document.getElementById('dashboard').style.display = 'block';
    }


}

// Initialize app
const app = new InkSightApp();