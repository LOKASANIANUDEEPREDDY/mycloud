// Dark Mode Toggle Functionality
function initDarkMode() {
  // Check for saved preference or default to light mode
  const darkMode = localStorage.getItem('darkMode') === 'true';
  if (darkMode) {
    document.body.classList.add('dark-mode');
  }
  
  // Create toggle button
  const toggle = document.createElement('button');
  toggle.id = 'darkModeToggle';
  toggle.innerHTML = darkMode ? '☀️' : '🌙';
  toggle.title = darkMode ? 'Switch to Light Mode' : 'Switch to Dark Mode';
  // Check if there's a requests icon and adjust position accordingly
  const hasRequestsIcon = document.querySelector('.requests-icon');
  const rightPosition = hasRequestsIcon ? '90px' : '20px';
  
  toggle.style.cssText = `
    position: fixed;
    top: 20px;
    right: ${rightPosition};
    width: 50px;
    height: 50px;
    border-radius: 50%;
    border: 2px solid rgba(255, 255, 255, 0.3);
    background: rgba(255, 255, 255, 0.1);
    backdrop-filter: blur(10px);
    font-size: 24px;
    cursor: pointer;
    box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    transition: all 0.3s;
    z-index: 1000;
  `;
  
  toggle.addEventListener('click', () => {
    document.body.classList.toggle('dark-mode');
    const isDark = document.body.classList.contains('dark-mode');
    localStorage.setItem('darkMode', isDark);
    toggle.innerHTML = isDark ? '☀️' : '🌙';
    toggle.title = isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode';
  });
  
  toggle.addEventListener('mouseenter', () => {
    toggle.style.transform = 'scale(1.1) rotate(15deg)';
  });
  
  toggle.addEventListener('mouseleave', () => {
    toggle.style.transform = 'scale(1) rotate(0deg)';
  });
  
  document.body.appendChild(toggle);
}

// Add dark mode styles
const darkModeStyles = document.createElement('style');
darkModeStyles.textContent = `
  .dark-mode {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%) !important;
    color: #e0e0e0 !important;
  }
  
  .dark-mode .container {
    color: #e0e0e0 !important;
  }
  
  .dark-mode h2, .dark-mode h3, .dark-mode h4 {
    color: #f0f0f0 !important;
  }
  
  .dark-mode .upload-section,
  .dark-mode .files-section,
  .dark-mode .upload-area,
  .dark-mode .lock-container {
    background: #0f3460 !important;
    color: #e0e0e0 !important;
  }
  
  .dark-mode ul {
    background: transparent !important;
  }
  
  .dark-mode li {
    background: #16213e !important;
    border-color: #1a1a2e !important;
  }
  
  .dark-mode li:hover {
    background: #1a2332 !important;
  }
  
  .dark-mode input[type="text"],
  .dark-mode input[type="password"],
  .dark-mode input[type="file"],
  .dark-mode select,
  .dark-mode textarea {
    background: #16213e !important;
    color: #e0e0e0 !important;
    border-color: #2a4365 !important;
  }
  
  .dark-mode input::placeholder {
    color: #94a3b8 !important;
  }
  
  .dark-mode .back-btn,
  .dark-mode .select-file-btn {
    background: #0f3460 !important;
    color: #fb8500 !important;
    border-color: #fb8500 !important;
  }
  
  .dark-mode .back-btn:hover,
  .dark-mode .select-file-btn:hover {
    background: #fb8500 !important;
    color: white !important;
  }
  
  .dark-mode .empty-state {
    color: #94a3b8 !important;
  }
  
  .dark-mode a {
    color: #fb8500 !important;
  }
  
  .dark-mode .file-name {
    color: #e0e0e0 !important;
  }
  
  .dark-mode small {
    color: #94a3b8 !important;
  }
  
  .dark-mode #darkModeToggle {
    background: #0f3460 !important;
    border-color: #fb8500 !important;
  }
  
  .dark-mode .tab {
    background: #16213e !important;
    color: #94a3b8 !important;
  }
  
  .dark-mode .tab.active {
    background: #fb8500 !important;
    color: white !important;
  }
`;

document.head.appendChild(darkModeStyles);

// Initialize on page load
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initDarkMode);
} else {
  initDarkMode();
}
