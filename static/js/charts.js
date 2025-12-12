// charts.js - uses window.hmsChartData populated in template
window.addEventListener('load', function() {
  if (window.hmsChartData && document.getElementById('apptsChart')) {
    const ctx = document.getElementById('apptsChart').getContext('2d');
    new Chart(ctx, {
      type: 'bar',
      data: {
        labels: window.hmsChartData.labels,
        datasets: [{
          label: 'Appointments',
          data: window.hmsChartData.data,
          borderWidth: 1
        }]
      },
      options: {
        scales: { y: { beginAtZero: true, precision: 0 } }
      }
    });
  }
});