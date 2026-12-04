// QUEUEMIND AI - JAVASCRIPT

// Smooth scrolling for navigation links
document.querySelectorAll('nav a').forEach(link => {
    link.addEventListener('click', function(event) {
        event.preventDefault();

        const target = document.querySelector(
            this.getAttribute('href')
        );

        if (target) {
            target.scrollIntoView({
                behavior: 'smooth'
            });
        }
    });
});

// Get Started button
const loginButton = document.querySelector('.login-btn');

loginButton.addEventListener('click', function() {
    document.querySelector('#features').scrollIntoView({
        behavior: 'smooth'
    });
});

// Explore Services button
const exploreButton = document.querySelector('.primary-btn');

exploreButton.addEventListener('click', function() {
    document.querySelector('#features').scrollIntoView({
        behavior: 'smooth'
    });
});

console.log('QueueMind AI website loaded successfully!');
// CONNECT TO QUEUEMIND AI BACKEND

async function loadQueueData() {
    try {
        const response = await fetch('http://127.0.0.1:5000/api/queue');

        const data = await response.json();

        document.getElementById("waitingCount").textContent = data.waiting;
        document.getElementById("counterCount").textContent = data.active_counters;
        document.getElementById("averageWait").textContent = data.average_wait + " min";

    } catch (error) {
        console.log("Backend connection failed:", error);
    }
}

loadQueueData();