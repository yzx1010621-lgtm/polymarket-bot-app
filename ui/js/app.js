// filepath: c:\Users\Administrator\Desktop\polymarket-bot-app\ui\js\app.js
// Animated 5-minute smooth price curve with target and final price markers.
import * as echartsModule from './echarts.js';

const echarts = (echartsModule && Object.keys(echartsModule).length) ? echartsModule : window.echarts;

function initChart() {
    const chartEl = document.getElementById('chart');
    if (!chartEl) return;
    if (!echarts) {
        console.warn('echarts not found');
        chartEl.textContent = 'Chart library not available';
        return;
    }

    const totalDuration = 5 * 60 * 1000; // 5 minutes
    // Use 4s spacing (polymarket-like). 5 minutes / 4s = 75 points.
    const points = 75; // number of real data points
    const interval = 4000; // 4 seconds per point
    const displayCount = points + 1; // keep one extra empty slot on the right to reserve ~4s space

    const targetPrice = 78057.89;
    const finalPrice = 77976.92;

    function lerp(a, b, t) { return a + (b - a) * t; }
    function smoothNoise(i) { return Math.sin(i * 0.37) * 6 + Math.cos(i * 0.73) * 2; }

    const startPrice = finalPrice + 120;
    const times = []; // Date objects
    const timeLabels = []; // HH:MM labels for xAxis
    const prices = [];
    const now = Date.now();
    for (let i = 0; i < points; i++) {
        const t = now - (points - 1 - i) * interval;
        const d = new Date(t);
        times.push(d);
        timeLabels.push(d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
        const frac = i / (points - 1);
        prices.push(parseFloat((lerp(startPrice, finalPrice, frac) + smoothNoise(i) * 0.02).toFixed(2)));
    }
    // Add a reserved blank slot on the right (represents ~4s padding)
    timeLabels.push('');
    times.push(new Date(now + interval));
    prices.push(prices[prices.length - 1]);

    const chart = echarts.init(chartEl);
    const baseSeries = {
        name: 'Price',
        type: 'line',
        data: prices,
        smooth: true,
        showSymbol: false,
        lineStyle: { width: 2, color: '#2f89fc' },
        areaStyle: { color: 'rgba(47,137,252,0.08)' },
        markLine: {
            silent: true,
            symbol: ['none', 'none'],
            label: { show: true, formatter: p => p.name + ': $' + p.value },
            data: [
                { yAxis: targetPrice, name: 'Target', lineStyle: { type: 'dashed', color: '#e53935' } },
                { yAxis: finalPrice, name: 'Final', lineStyle: { type: 'solid', color: '#4caf50' } }
            ]
        }
    };

    const option = {
        animation: false,
        tooltip: { trigger: 'axis' },
        xAxis: {
            type: 'category',
            data: timeLabels,
            boundaryGap: false,
            axisLabel: {
                // show only 8 labels across, keep the rightmost label blank (reserved 4s)
                formatter: function (val, idx) {
                    if (idx === 0 && timeLabels.length) {
                        const start = timeLabels[0];
                        // show range up to the last real label (exclude reserved blank)
                        const end = timeLabels[Math.max(0, timeLabels.length - 2)];
                        return start + ' - ' + end;
                    }
                    // hide the reserved rightmost label
                    if (idx === timeLabels.length - 1) return '';
                    // compute step to show 8 ticks (including the left combined label)
                    const step = Math.ceil((Math.max(1, timeLabels.length - 1)) / 7);
                    if (idx % step === 0) return val;
                    return '';
                }
            },
            axisTick: { alignWithLabel: true }
        },
        yAxis: { type: 'value', scale: true, splitLine: { show: true, lineStyle: { type: 'dashed', color: '#9e9e9e' } } },
        grid: { left: 6, right: '6%', top: '12%', bottom: '10%' },
        series: [baseSeries],
        graphic: []
    };

    chart.setOption(option);

    function updatePriceDom(price, prev) {
        const priceEl = document.getElementById('price');
        const changeEl = document.getElementById('priceChange');
        if (priceEl) priceEl.textContent = '$' + price.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        if (changeEl && typeof prev === 'number') {
            const diff = price - prev; const sign = diff >= 0 ? '+' : '';
            changeEl.textContent = sign + diff.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
            changeEl.className = 'change ' + (diff >= 0 ? 'up' : 'down');
        }
    }

    let idx = points;
    let prevPrice = prices[prices.length - 1];
    updatePriceDom(prevPrice, null);

    // WebSocket connection to receive real-time prices
    let socket = null;
    let reconnectDelay = 1000;
    let lastMsgTime = Date.now();

    function getWsUrl() {
        try {
            if (location && location.protocol && location.protocol.startsWith('http') && location.host) {
                const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
                return proto + '//' + location.host + '/ws';
            }
        } catch (e) {}
        return 'ws://localhost:8000/ws';
    }

    function connect() {
        const url = getWsUrl();
        try {
            socket = new WebSocket(url);
        } catch (err) {
            console.error('WebSocket init failed', err);
            scheduleReconnect();
            return;
        }

        socket.addEventListener('open', () => {
            console.log('WebSocket connected to', url);
            reconnectDelay = 1000;
        });

        socket.addEventListener('message', (ev) => {
            try {
                const data = JSON.parse(ev.data);
                if (typeof data.price !== 'number') return;
                const price = data.price;
                const time = data.time ? new Date(data.time) : new Date();
                // push the real data point
                times.push(time);
                timeLabels.push(time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
                prices.push(price);
                // keep only the recent `points` real entries, then append one reserved blank slot
                while (times.length > points) times.shift();
                while (timeLabels.length > points) timeLabels.shift();
                while (prices.length > points) prices.shift();
                // append reserved blank slot to create the right padding (shows as empty label)
                timeLabels.push('');
                times.push(new Date(Date.now() + interval));
                prices.push(prices[prices.length - 1]);
                // ensure final arrays equal displayCount
                while (timeLabels.length > displayCount) timeLabels.shift();
                while (times.length > displayCount) times.shift();
                while (prices.length > displayCount) prices.shift();
                chart.setOption({ xAxis: { data: timeLabels }, series: [{ data: prices }] });
                updatePriceDom(price, prevPrice);
                prevPrice = price;
                idx++;
                lastMsgTime = Date.now();
            } catch (err) {
                console.warn('Malformed WS message', err);
            }
        });

        socket.addEventListener('close', () => {
            console.warn('WebSocket closed, reconnecting in', reconnectDelay);
            lastMsgTime = 0;
            scheduleReconnect();
        });

        socket.addEventListener('error', (e) => {
            console.error('WebSocket error', e);
            try { socket.close(); } catch (e) {}
        });
    }

    function scheduleReconnect() {
        setTimeout(() => {
            reconnectDelay = Math.min(30000, Math.max(1000, reconnectDelay * 1.5));
            connect();
        }, reconnectDelay);
    }

    connect();

    // Fallback timer: animate toward finalPrice when no recent WS messages
    const fallbackTimer = setInterval(() => {
        if (socket && socket.readyState === WebSocket.OPEN && (Date.now() - lastMsgTime) < 2000) return;
        const progress = Math.min(1, (idx - (points - 1)) / (points));
        const eased = 1 - Math.pow(1 - progress, 2);
        const nextPrice = parseFloat((lerp(prevPrice, finalPrice, eased) + smoothNoise(idx) * 0.02).toFixed(2));

        const nowDate = new Date();
        // push real point, then maintain only `points` real entries and re-append reserved blank slot
        times.push(nowDate);
        timeLabels.push(nowDate.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
        prices.push(nextPrice);
        while (times.length > points) times.shift();
        while (timeLabels.length > points) timeLabels.shift();
        while (prices.length > points) prices.shift();
        // reserved blank slot for right padding
        timeLabels.push('');
        times.push(new Date(Date.now() + interval));
        prices.push(prices[prices.length - 1]);
        while (timeLabels.length > displayCount) timeLabels.shift();
        while (times.length > displayCount) times.shift();
        while (prices.length > displayCount) prices.shift();

        chart.setOption({ xAxis: { data: timeLabels }, series: [{ data: prices }] });

        updatePriceDom(nextPrice, prevPrice);
        prevPrice = nextPrice; idx++;

        if ((idx - points) * interval >= totalDuration) {
            clearInterval(fallbackTimer);
            // show final/target lines persistently
            chart.setOption({ series: [{ markLine: { silent: true, symbol: ['none', 'none'], label: { show: true, formatter: p => p.name + ': $' + p.value }, data: [{ yAxis: targetPrice, name: 'Target', lineStyle: { type: 'dashed', color: '#e53935' } }, { yAxis: finalPrice, name: 'Final', lineStyle: { type: 'solid', color: '#4caf50' } }] } }] });
            updatePriceDom(finalPrice, prevPrice);
        }
    }, interval);

    // Ensure chart resizes on window resize or when container size changes (prevents needing manual refresh after zoom)
    let resizeTimeout;
    function doResize() {
        if (!chart) return;
        clearTimeout(resizeTimeout);
        resizeTimeout = setTimeout(() => {
            try { chart.resize(); } catch (e) { console.warn('chart resize failed', e); }
        }, 120);
    }

    window.addEventListener('resize', doResize);

    if (typeof ResizeObserver !== 'undefined') {
        const ro = new ResizeObserver(doResize);
        ro.observe(chartEl);
        const volEl = document.getElementById('volumeChart');
        if (volEl) ro.observe(volEl);
        const rightEl = document.querySelector('.right');
        if (rightEl) ro.observe(rightEl);
    }

}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initChart); else initChart();
