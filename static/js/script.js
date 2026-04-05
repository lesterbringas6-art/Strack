// Student Activity Tracker - JavaScript Functions
// ===============================================

document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips and popovers
    initializeBootstrap();
    
    // Add dynamic functionality
    setupFormValidation();
    setupTableFilters();
    setupAutoHideAlerts();
    
    // Handle admin secret code toggle on registration page
    const roleSelect = document.getElementById('role');
    if (roleSelect) {
        roleSelect.addEventListener('change', toggleAdminSecretCode);
    }
});

// ============================================
// Bootstrap Initialization
// ============================================

function initializeBootstrap() {
    // Initialize all Bootstrap tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Initialize all Bootstrap popovers
    const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    popoverTriggerList.map(function(popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });
}

// ============================================
// Form Validation
// ============================================

function setupFormValidation() {
    const forms = document.querySelectorAll('form');
    
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (!form.checkValidity()) {
                e.preventDefault();
                e.stopPropagation();
            }
            form.classList.add('was-validated');
        });
    });
}

// Validate form inputs on change
function validateInput(input) {
    if (input.checkValidity() === false) {
        input.classList.add('is-invalid');
        input.classList.remove('is-valid');
    } else {
        input.classList.remove('is-invalid');
        input.classList.add('is-valid');
    }
}

// ============================================
// Table Filtering
// ============================================

function setupTableFilters() {
    const searchInputs = document.querySelectorAll('input[placeholder*="Search"], input[placeholder*="search"]');
    
    searchInputs.forEach(input => {
        input.addEventListener('keyup', function() {
            filterTable(this);
        });
    });
}

function filterTable(input) {
    const filter = input.value.toUpperCase();
    const table = input.closest('form')?.querySelector('table') || document.querySelector('table');
    
    if (!table) return;
    
    const rows = table.querySelectorAll('tbody tr');
    
    rows.forEach(row => {
        let text = row.innerText.toUpperCase();
        row.style.display = text.includes(filter) ? '' : 'none';
    });
}

// ============================================
// Auto-Hide Alerts
// ============================================

function setupAutoHideAlerts() {
    const alerts = document.querySelectorAll('.alert');
    
    alerts.forEach(alert => {
        // Auto-hide success alerts after 5 seconds
        if (alert.classList.contains('alert-success')) {
            setTimeout(() => {
                const bsAlert = new bootstrap.Alert(alert);
                bsAlert.close();
            }, 5000);
        }
    });
}

// ============================================
// File Upload Validation
// ============================================

function validateFileUpload(input) {
    const file = input.files[0];
    const allowedExtensions = ['txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'mp4', 'avi', 'mov'];
    const maxSize = 10 * 1024 * 1024; // 10 MB

    if (file) {
        const fileName = file.name;
        const fileSize = file.size;
        const fileExtension = fileName.split('.').pop().toLowerCase();

        if (!allowedExtensions.includes(fileExtension)) {
            alert('Invalid file format. Allowed: ' + allowedExtensions.join(', '));
            input.value = '';
            return false;
        }

        if (fileSize > maxSize) {
            alert('File size exceeds 10 MB limit.');
            input.value = '';
            return false;
        }

        return true;
    }
}

// ============================================
// Grade Submission
// ============================================

function submitGrade(submissionId) {
    const gradeInput = document.getElementById('grade_' + submissionId);
    const grade = parseFloat(gradeInput.value);

    if (isNaN(grade) || grade < 0 || grade > 100) {
        alert('Please enter a valid grade between 0 and 100');
        return false;
    }

    return true;
}

// ============================================
// Class Code Display
// ============================================

function copyClassCode(code) {
    navigator.clipboard.writeText(code);
    alert('Class code copied to clipboard!');
}

// ============================================
// Date/Time Formatting
// ============================================

function formatDate(date) {
    const options = { year: 'numeric', month: 'long', day: 'numeric' };
    return new Date(date).toLocaleDateString(undefined, options);
}

function formatTime(date) {
    const options = { hour: '2-digit', minute: '2-digit' };
    return new Date(date).toLocaleTimeString(undefined, options);
}

function formatDateTime(date) {
    return formatDate(date) + ' ' + formatTime(date);
}

// ============================================
// Utility Functions
// ============================================

function showConfirmDialog(message) {
    return confirm(message);
}

function showAlert(message, type = 'info') {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
    alertDiv.setAttribute('role', 'alert');
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
    `;
    
    const mainContent = document.querySelector('.main-content');
    if (mainContent) {
        mainContent.insertBefore(alertDiv, mainContent.firstChild);
    }
}

// ============================================
// Navigation Functions
// ============================================

function goToPage(url) {
    window.location.href = url;
}

function goBack() {
    window.history.back();
}

// ============================================
// Dashboard Charts (if needed)
// ============================================

function initializeCharts() {
    // Placeholder for chart initialization
    // Can be integrated with Chart.js or similar library
    console.log('Charts initialized');
}

// ============================================
// Export Functions
// ============================================

function exportToCSV(tableId, filename = 'export.csv') {
    const table = document.getElementById(tableId);
    if (!table) return;

    let csv = [];
    const rows = table.querySelectorAll('tr');

    rows.forEach(row => {
        const cols = row.querySelectorAll('td, th');
        const csvRow = [];
        cols.forEach(col => {
            csvRow.push('"' + col.innerText + '"');
        });
        csv.push(csvRow.join(','));
    });

    downloadCSV(csv.join('\n'), filename);
}

function downloadCSV(csv, filename) {
    const csvFile = new Blob([csv], { type: 'text/csv' });
    const downloadLink = document.createElement('a');
    downloadLink.href = URL.createObjectURL(csvFile);
    downloadLink.download = filename;
    document.body.appendChild(downloadLink);
    downloadLink.click();
    document.body.removeChild(downloadLink);
}

// ============================================
// Real-time Clock (Optional)
// ============================================

function updateClock() {
    const clockElement = document.querySelector('#clock');
    if (!clockElement) return;

    const now = new Date();
    clockElement.textContent = now.toLocaleTimeString();
}

setInterval(updateClock, 1000);

// ============================================
// Keyboard Shortcuts
// ============================================

document.addEventListener('keydown', function(event) {
    // Alt + L: Logout
    if (event.altKey && event.key === 'l') {
        const logoutButton = document.querySelector('a[href="/logout"]');
        if (logoutButton) {
            logoutButton.click();
        }
    }

    // Alt + H: Home/Dashboard
    if (event.altKey && event.key === 'h') {
        window.location.href = '/dashboard';
    }
});

// ============================================
// Loading State
// ============================================

function setLoadingState(button, isLoading = true) {
    if (isLoading) {
        button.disabled = true;
        button.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Loading...';
    } else {
        button.disabled = false;
        button.innerHTML = button.dataset.originalText || 'Submit';
    }
}

// Store original button text before setting loading state
document.querySelectorAll('button[type="submit"]').forEach(btn => {
    btn.dataset.originalText = btn.innerHTML;
});

// ============================================
// Responsive Menu Toggle
// ============================================

function toggleMobileMenu() {
    const navbarCollapse = document.querySelector('.navbar-collapse');
    if (navbarCollapse) {
        navbarCollapse.classList.toggle('show');
    }
}

// ============================================
// Dark Mode Toggle (Optional)
// ============================================

function toggleDarkMode() {
    document.body.classList.toggle('dark-mode');
    localStorage.setItem('darkMode', document.body.classList.contains('dark-mode'));
}

// Load dark mode preference
function loadDarkModePreference() {
    if (localStorage.getItem('darkMode') === 'true') {
        document.body.classList.add('dark-mode');
    }
}

loadDarkModePreference();

// ============================================
// Session Timeout Warning
// ============================================

let inactivityTimeout;

function resetInactivityTimer() {
    clearTimeout(inactivityTimeout);
    
    inactivityTimeout = setTimeout(() => {
        showAlert('Your session is about to expire due to inactivity.', 'warning');
        
        // Logout after additional 2 minutes
        setTimeout(() => {
            window.location.href = '/logout';
        }, 120000);
    }, 14 * 60 * 1000); // 14 minutes
}

document.addEventListener('mousemove', resetInactivityTimer);
document.addEventListener('keypress', resetInactivityTimer);
document.addEventListener('click', resetInactivityTimer);

// Initialize timer
resetInactivityTimer();

// ============================================
// Admin Secret Code Toggle
// ============================================

function toggleAdminSecretCode() {
    const roleSelect = document.getElementById('role');
    const adminSecretCodeDiv = document.getElementById('admin_secret_code_div');
    const adminSecretCodeInput = document.getElementById('admin_secret_code');
    
    if (roleSelect && adminSecretCodeDiv) {
        if (roleSelect.value === 'admin') {
            adminSecretCodeDiv.style.display = 'block';
            if (adminSecretCodeInput) {
                adminSecretCodeInput.required = true;
            }
        } else {
            adminSecretCodeDiv.style.display = 'none';
            if (adminSecretCodeInput) {
                adminSecretCodeInput.required = false;
                adminSecretCodeInput.value = '';
            }
        }
    }
}

// ============================================
// Mobile Detection
// ============================================

function isMobileDevice() {
    return /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
}

// Add mobile class to body if on mobile
if (isMobileDevice()) {
    document.body.classList.add('mobile-device');
}

console.log('Student Activity Tracker - Scripts loaded successfully');
