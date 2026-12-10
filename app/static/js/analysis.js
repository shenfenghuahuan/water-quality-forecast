/**
 * 分析驾驶舱页面 JavaScript
 */

// 全局变量
let map = null;
let trendChart = null;
let qualityPieChart = null;
let parametersChart = null;
let markers = [];

// 缓存配置
const CACHE_DURATION = 5 * 60 * 1000; // 5分钟，单位毫秒

/**
 * 生成缓存键
 */
function generateCacheKey(url, params) {
    const paramStr = JSON.stringify(params || {});
    return `${url}_${paramStr}`;
}

/**
 * 检查缓存是否有效
 */
function isCacheValid(cacheItem) {
    if (!cacheItem || !cacheItem.timestamp) {
        return false;
    }
    const now = Date.now();
    return now - cacheItem.timestamp < CACHE_DURATION;
}

/**
 * 获取缓存数据
 */
function getCache(key) {
    try {
        const cacheItem = localStorage.getItem(key);
        if (cacheItem) {
            const parsed = JSON.parse(cacheItem);
            if (isCacheValid(parsed)) {
                return parsed.data;
            }
        }
    } catch (error) {
        console.error('读取缓存失败:', error);
    }
    return null;
}

/**
 * 设置缓存数据
 */
function setCache(key, data) {
    try {
        const cacheItem = {
            timestamp: Date.now(),
            data: data
        };
        localStorage.setItem(key, JSON.stringify(cacheItem));
    } catch (error) {
        console.error('设置缓存失败:', error);
    }
}

/**
 * 带有缓存的GET请求
 */
function cachedGet(url, params) {
    return new Promise((resolve, reject) => {
        const cacheKey = generateCacheKey(url, params);
        const cachedData = getCache(cacheKey);
        
        if (cachedData) {
            // 直接返回缓存数据
            resolve(cachedData);
            return;
        }
        
        // 缓存不存在或已过期，发送请求
        $.get(url, params)
            .done((data) => {
                setCache(cacheKey, data);
                resolve(data);
            })
            .fail((error) => {
                reject(error);
            });
    });
}

// 页面初始化
$(document).ready(function() {
    initMap();
    initCharts();
    bindEvents();
    
    // 延迟加载：先加载关键数据
    loadCriticalData();
    
    // 手动触发一次滚动事件，确保图表能被检测到
    setTimeout(function() {
        $(window).trigger('scroll');
    }, 500);
});

/**
 * 初始化地图
 */
function initMap() {
    map = L.map('mapContainer').setView([35.86, 104.19], 4);
    
    // 使用浅色地图瓦片（学术风格）
    L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        subdomains: 'abcd',
        maxZoom: 19
    }).addTo(map);
}

/**
 * 初始化图表
 */
function initCharts() {
    // 趋势图
    trendChart = echarts.init(document.getElementById('trendChart'), 'dark-tech');
    
    // 饼图
    qualityPieChart = echarts.init(document.getElementById('qualityPieChart'), 'dark-tech');
    
    // 参数图
    parametersChart = echarts.init(document.getElementById('parametersChart'), 'dark-tech');
    
    // 响应式调整
    window.addEventListener('resize', function() {
        trendChart && trendChart.resize();
        qualityPieChart && qualityPieChart.resize();
        parametersChart && parametersChart.resize();
    });
}

/**
 * 检查元素是否在可视区域内
 */
function isElementInViewport(el) {
    const rect = el.getBoundingClientRect();
    const windowHeight = window.innerHeight || document.documentElement.clientHeight;
    const windowWidth = window.innerWidth || document.documentElement.clientWidth;
    
    // 宽松的判断条件：只要元素的20%以上在可视区域内就算可见
    const isVisible = (
        rect.bottom >= 0 &&
        rect.right >= 0 &&
        rect.top <= windowHeight &&
        rect.left <= windowWidth
    );
    
    return isVisible;
}

/**
 * 绑定事件
 */
function bindEvents() {
    // 分析按钮点击
    $('#analyzeBtn').click(function() {
        loadAnalysisData();
    });
    
    // 粒度切换
    $('.btn-group .btn').click(function() {
        $(this).siblings().removeClass('active');
        $(this).addClass('active');
        loadTrendData($(this).data('granularity'));
    });
    
    // 滚动监听，实现图表按需加载
    let chartsLoaded = {
        trendChart: false,
        qualityCharts: false
    };
    
    $(window).on('scroll', function() {
        const params = {
            start_date: $('#startDate').val(),
            end_date: $('#endDate').val(),
            province: $('#provinceSelect').val()
        };
        
        // 获取图表元素
        const trendChartEl = document.getElementById('trendChart');
        const qualityPieChartEl = document.getElementById('qualityPieChart');
        
        // 检查趋势图是否在可视区域内
        const isTrendVisible = isElementInViewport(trendChartEl);
        if (!chartsLoaded.trendChart && isTrendVisible) {
            console.log('趋势图进入可视区域，开始加载数据');
            chartsLoaded.trendChart = true;
            cachedGet('/api/analysis/ammonia-trend', {...params, granularity: 'month'}).then(function(res) {
                if (res.success) {
                    console.log('趋势图数据加载成功');
                    updateTrendChart(res.data);
                } else {
                    console.error('趋势图数据加载失败:', res.message || '未知错误');
                }
            }).catch(function(error) {
                console.error('加载趋势数据失败:', error);
            });
        }
        
        // 检查水质分布图表是否在可视区域内
        const isQualityVisible = isElementInViewport(qualityPieChartEl);
        if (!chartsLoaded.qualityCharts && isQualityVisible) {
            console.log('水质分布图表进入可视区域，开始加载数据');
            chartsLoaded.qualityCharts = true;
            loadQualityDistribution(params);
        }
        
        // 如果所有图表都已加载，移除滚动监听
        if (chartsLoaded.trendChart && chartsLoaded.qualityCharts) {
            console.log('所有图表数据已加载，移除滚动监听');
            $(window).off('scroll');
        }
    });
}

/**
 * 加载关键数据（KPIs + 地图概览）
 */
function loadCriticalData() {
    showLoading();
    
    const params = {
        start_date: $('#startDate').val(),
        end_date: $('#endDate').val(),
        province: $('#provinceSelect').val()
    };
    
    // 只请求关键数据：KPIs 和地图数据
    Promise.all([
        cachedGet('/api/analysis/kpis', params),
        cachedGet('/api/analysis/map-data', params)
    ]).then(function([kpiRes, mapRes]) {
        hideLoading();
        
        if (kpiRes.success) {
            updateKPIs(kpiRes.data);
        }
        
        if (mapRes.success) {
            updateMap(mapRes.data);
        }
        
    }).catch(function(error) {
        hideLoading();
        console.error('加载关键数据失败:', error);
    });
}

/**
 * 加载分析数据（完整数据）
 */
function loadAnalysisData() {
    showLoading();
    
    const params = {
        start_date: $('#startDate').val(),
        end_date: $('#endDate').val(),
        province: $('#provinceSelect').val()
    };
    
    // 并行请求所有数据
    Promise.all([
        cachedGet('/api/analysis/kpis', params),
        cachedGet('/api/analysis/map-data', params),
        cachedGet('/api/analysis/ammonia-trend', {...params, granularity: 'month'}),
        cachedGet('/api/analysis/quality-distribution', params)
    ]).then(function([kpiRes, mapRes, trendRes, qualityRes]) {
        hideLoading();
        
        if (kpiRes.success) {
            updateKPIs(kpiRes.data);
        }
        
        if (mapRes.success) {
            updateMap(mapRes.data);
        }
        
        if (trendRes.success) {
            updateTrendChart(trendRes.data);
        }
        
        if (qualityRes.success) {
            updateQualityCharts(qualityRes.data);
        }
        
    }).catch(function(error) {
        hideLoading();
        console.error('加载数据失败:', error);
    });
}

/**
 * 更新 KPI 卡片
 */
function updateKPIs(data) {
    // 动画效果更新数字
    animateValue('#kpiTotalSamples', data.total_samples);
    animateValue('#kpiAvgAmmonia', data.avg_ammonia, 4);
    animateValue('#kpiGoodRate', data.good_quality_rate, 2);
    
    // 最差站点
    if (data.worst_site && data.worst_site.name) {
        $('#kpiWorstSite').html(
            `<span style="font-size: 0.9rem;">${data.worst_site.name}</span><br>` +
            `<small class="text-warning">${data.worst_site.avg_ammonia} mg/L</small>`
        );
    } else {
        $('#kpiWorstSite').text('--');
    }
}

/**
 * 数字动画效果
 */
function animateValue(selector, value, decimals = 0) {
    const $el = $(selector);
    const start = parseFloat($el.text()) || 0;
    const end = parseFloat(value) || 0;
    const duration = 500;
    const startTime = performance.now();
    
    function update(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        const current = start + (end - start) * progress;
        $el.text(current.toFixed(decimals));
        
        if (progress < 1) {
            requestAnimationFrame(update);
        }
    }
    
    requestAnimationFrame(update);
}

/**
 * 更新地图标记
 */
function updateMap(sites) {
    // 清除现有标记
    markers.forEach(m => map.removeLayer(m));
    markers = [];
    
    if (!sites || sites.length === 0) {
        return;
    }
    
    // 添加新标记
    sites.forEach(site => {
        const color = getQualityColor(site.avg_ammonia);
        
        const marker = L.circleMarker([site.latitude, site.longitude], {
            radius: 8,
            fillColor: color,
            color: '#6c757d',
            weight: 2,
            opacity: 1,
            fillOpacity: 0.8
        }).addTo(map);
        
        // 弹出框
        marker.bindPopup(`
            <div style="min-width: 200px;">
                <h6 style="margin-bottom: 8px; color: #0d6efd;">${site.site_name}</h6>
                <p style="margin: 4px 0; color: #495057;">省份: ${site.province}</p>
                <p style="margin: 4px 0; color: #495057;">数据量: ${site.data_count} 条</p>
                <p style="margin: 4px 0;">
                    平均氨氮: <span style="color: ${color}; font-weight: bold;">${site.avg_ammonia} mg/L</span>
                </p>
            </div>
        `);
        
        markers.push(marker);
    });
    
    // 调整视图以包含所有标记
    if (markers.length > 0) {
        const group = L.featureGroup(markers);
        map.fitBounds(group.getBounds().pad(0.1));
    }
}

/**
 * 根据氨氮值获取颜色
 */
function getQualityColor(ammonia) {
    if (ammonia < 0.5) return '#00e676';  // 优
    if (ammonia < 1.0) return '#ffeb3b';  // 良
    if (ammonia < 1.5) return '#ff9800';  // 中
    return '#f44336';  // 差
}

/**
 * 更新趋势图
 */
function updateTrendChart(data) {
    const xData = data.map(d => d.month || d.year);
    const yData = data.map(d => d.avg_ammonia);
    
    const option = {
        tooltip: {
            trigger: 'axis',
            formatter: function(params) {
                return `${params[0].name}<br/>平均氨氮: <b>${params[0].value}</b> mg/L`;
            }
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            top: '10%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            data: xData,
            axisLabel: {
                rotate: 45
            }
        },
        yAxis: {
            type: 'value',
            name: '氨氮 (mg/L)',
            nameTextStyle: {
                color: '#495057'
            }
        },
        series: [{
            name: '平均氨氮',
            type: 'line',
            data: yData,
            smooth: true,
            symbol: 'circle',
            symbolSize: 8,
            lineStyle: {
                color: '#0d6efd',
                width: 3
            },
            itemStyle: {
                color: '#0d6efd'
            },
            areaStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                    { offset: 0, color: 'rgba(13, 110, 253, 0.2)' },
                    { offset: 1, color: 'rgba(13, 110, 253, 0.02)' }
                ])
            },
            markLine: {
                silent: true,
                data: [
                    {
                        yAxis: 1.0,
                        lineStyle: { color: '#ffc107', type: 'dashed' },
                        label: { formatter: '警戒线 1.0', color: '#c69500' }
                    }
                ]
            }
        }]
    };
    
    trendChart.setOption(option);
}

/**
 * 加载趋势数据
 */
function loadTrendData(granularity) {
    const params = {
        start_date: $('#startDate').val(),
        end_date: $('#endDate').val(),
        province: $('#provinceSelect').val(),
        granularity: granularity
    };
    
    cachedGet('/api/analysis/ammonia-trend', params).then(function(res) {
        if (res.success) {
            updateTrendChart(res.data);
        }
    }).catch(function(error) {
        console.error('加载趋势数据失败:', error);
    });
}

/**
 * 加载水质分布数据
 */
function loadQualityDistribution(params) {
    cachedGet('/api/analysis/quality-distribution', params).then(function(res) {
        if (res.success) {
            updateQualityCharts(res.data);
        }
    }).catch(function(error) {
        console.error('加载水质分布数据失败:', error);
    });
}

/**
 * 更新水质分布图表
 */
function updateQualityCharts(data) {
    const classes = ['Ⅰ', 'Ⅱ', 'Ⅲ', 'Ⅳ', 'Ⅴ', '劣Ⅴ'];
    const colors = ['#198754', '#20c997', '#ffc107', '#fd7e14', '#dc3545', '#b02a37'];
    const qualityLabels = ['Ⅰ类（优）', 'Ⅱ类（良）', 'Ⅲ类（中）', 'Ⅳ类（差）', 'Ⅴ类（很差）', '劣Ⅴ类（极差）'];
    
    const distribution = data.distribution || {};
    const totalSamples = data.total || 0;
    
    // 构建饼图数据
    const pieData = classes.map((cls, i) => {
        const item = distribution[cls] || { count: 0, percentage: 0 };
        return {
            name: qualityLabels[i],
            value: item.count,
            itemStyle: { color: colors[i] }
        };
    }).filter(d => d.value > 0);
    
    // 饼图
    qualityPieChart.setOption({
        title: {
            text: '水质等级分布',
            subtext: `总样本数: ${totalSamples.toLocaleString()}`,
            left: 'center',
            top: '5%',
            textStyle: { color: '#212529', fontSize: 18 },
            subtextStyle: { color: '#495057', fontSize: 14 }
        },
        tooltip: {
            trigger: 'item',
            formatter: function(params) {
                const cls = classes[qualityLabels.indexOf(params.name)];
                const item = distribution[cls] || { count: 0, percentage: 0 };
                return `${params.name}<br/>样本数: <b>${params.value.toLocaleString()}</b><br/>占比: <b>${item.percentage}%</b>`;
            }
        },
        legend: {
            orient: 'vertical',
            right: '5%',
            top: 'center',
            textStyle: { color: '#495057', fontSize: 12 }
        },
        series: [{
            type: 'pie',
            radius: ['45%', '70%'],
            center: ['40%', '55%'],
            avoidLabelOverlap: true,
            label: {
                show: true,
                formatter: '{b}\n{d}%',
                fontSize: 11,
                color: '#212529'
            },
            emphasis: {
                label: {
                    show: true,
                    fontSize: 13,
                    fontWeight: 'bold'
                }
            },
            data: pieData
        }]
    });
    
    // 获取参数平均值数据
    const params = data.parameters || {};
    updateParametersChart(params);
}

/**
 * 更新参数图表
 */
function updateParametersChart(params) {
    const paramNames = ['氨氮', 'pH', '溶解氧', '总磷', '总氮', '高锰酸盐指数'];
    const paramKeys = ['ammonia', 'ph', 'dissolved_oxygen', 'total_phosphorus', 'total_nitrogen', 'permanganate_index'];
    const paramUnits = ['mg/L', '', 'mg/L', 'mg/L', 'mg/L', 'mg/L'];
    const paramColors = ['#0d6efd', '#20c997', '#198754', '#fd7e14', '#6f42c1', '#dc3545'];
    
    const chartData = paramKeys.map((key, i) => ({
        name: paramNames[i],
        value: params[key] || 0,
        unit: paramUnits[i],
        itemStyle: { color: paramColors[i] }
    }));
    
    parametersChart.setOption({
        title: {
            text: '主要水质参数平均值',
            left: 'center',
            top: '5%',
            textStyle: { color: '#212529', fontSize: 18 }
        },
        tooltip: {
            trigger: 'axis',
            axisPointer: { type: 'shadow' },
            formatter: function(params) {
                const p = params[0];
                return `${p.name}<br/>平均值: <b>${p.value.toFixed(3)}</b> ${chartData[p.dataIndex].unit}`;
            }
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            top: '20%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            data: paramNames,
            axisLabel: {
                color: '#495057',
                interval: 0,
                rotate: 0,
                fontSize: 11
            },
            axisLine: { lineStyle: { color: '#adb5bd' } }
        },
        yAxis: {
            type: 'value',
            name: '平均值',
            nameTextStyle: { color: '#495057' },
            axisLabel: { color: '#495057' },
            splitLine: { lineStyle: { color: '#e9ecef', type: 'dashed' } }
        },
        series: [{
            type: 'bar',
            data: chartData,
            barWidth: '50%',
            label: {
                show: true,
                position: 'top',
                color: '#495057',
                fontSize: 10,
                formatter: function(params) {
                    return params.value.toFixed(2);
                }
            }
        }]
    });
}

/**
 * 显示加载中
 */
function showLoading() {
    // 显示加载遮罩
    if ($('#loadingOverlay').length === 0) {
        $('body').append(`
            <div id="loadingOverlay" style="position: fixed; top: 0; left: 0; width: 100%; height: 100%; 
                 background: rgba(0, 0, 0, 0.5); z-index: 9998; display: flex; align-items: center; justify-content: center;">
                <div class="spinner-border text-primary" role="status" style="width: 3rem; height: 3rem;">
                    <span class="visually-hidden">加载中...</span>
                </div>
            </div>
        `);
    } else {
        $('#loadingOverlay').show();
    }
}

/**
 * 隐藏加载中
 */
function hideLoading() {
    $('#loadingOverlay').fadeOut();
}
