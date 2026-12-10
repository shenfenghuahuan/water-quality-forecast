/**
 * 趋势预警页面 JavaScript
 */

// 全局变量
let forecastChart = null;
let predictionTrendChart = null;
let simulationTimer = null;
let historicalData = [];
let predictionData = [];

// 预警阈值
const ALERT_THRESHOLD = 0.2;
const DANGER_THRESHOLD = 0.3;

// 页面初始化
$(document).ready(function() {
    initChart();
    initPredictionTrendChart();
    bindEvents();
    loadSites();
    
    // 获取站点的数据时间范围，更新日期选择器
    $.get('/api/forecast/sites-with-data', {}, function(res) {
        if (res.success && res.data.length > 0) {
            // 获取所有站点中最晚的数据时间
            $.get('/api/forecast/data-range', { site_name: res.data[0].site_name }, function(rangeRes) {
                if (rangeRes.success) {
                    $('#referenceDate').attr('max', rangeRes.max_date);
                    $('#referenceDate').val(rangeRes.max_date);
                }
            });
        }
    });
});

/**
 * 初始化图表
 */
function initChart() {
    forecastChart = echarts.init(document.getElementById('forecastChart'), 'dark-tech');
    
    window.addEventListener('resize', function() {
        forecastChart && forecastChart.resize();
    });
    
    // 初始化空图表
    updateChart([], []);
}

/**
 * 初始化预测趋势图
 */
function initPredictionTrendChart() {
    predictionTrendChart = echarts.init(document.getElementById('predictionTrendChart'), 'dark-tech');
    
    window.addEventListener('resize', function() {
        predictionTrendChart && predictionTrendChart.resize();
    });
    
    // 初始化空图表
    predictionTrendChart.setOption({
        title: {
            text: '暂无预测数据',
            left: 'center',
            top: 'center',
            textStyle: { color: '#666', fontSize: 14 }
        }
    });
}

/**
 * 绑定事件
 */
function bindEvents() {
    // 流域选择变化
    $('#riverBasinSelect').change(function() {
        loadProvincesByBasin();
    });
    
    // 省份选择变化
    $('#provinceSelect').change(function() {
        loadSites();
    });
    
    // 站点选择变化
    $('#siteSelect').change(function() {
        // 获取站点值
        const siteValue = $(this).val();
        
        // 检查是否选择了有效站点
        const isSiteSelected = siteValue !== '' && siteValue !== '-1';
        
        // 启用/禁用预测按钮
        const $predictBtn = $('#startPredictBtn');
        $predictBtn.prop('disabled', !isSiteSelected);
        
        // 更新该站点的日期范围
        if (isSiteSelected) {
            updateDateRangeForSite(siteValue);
        }
    });
    
    // 开始预测
    $('#startPredictBtn').click(function(e) {
        // 检查按钮是否被禁用
        if ($(this).prop('disabled')) {
            e.preventDefault();
            return;
        }
        
        // 调用预测函数
        startPrediction();
    });
    
    // 典型预警案例
    $('#showTypicalCasesBtn').click(function() {
        loadTypicalCases();
    });
    
    // 关闭预警
    $('#dismissAlert').click(function() {
        $('#alertBox').fadeOut();
    });
}

/**
 * 重置图表和统计信息
 */
function resetChartAndStats() {
    stopSimulation();
    
    // 重置图表
    historicalData = [];
    predictionData = [];
    updateChart([], []);
    resetStats();
}

/**
 * 根据流域加载省份列表
 */
function loadProvincesByBasin() {
     const riverBasin = $('#riverBasinSelect').val();
     const $provinceSelect = $('#provinceSelect');
     const currentProvince = $provinceSelect.val();
     
     // 重置站点选择器
     const $siteSelect = $('#siteSelect');
     $siteSelect.empty();
     $siteSelect.append('<option value="-1">请先选择站点筛选条件</option>');
     $('#startPredictBtn').prop('disabled', true);
     
     // 重置省份选择器
     $provinceSelect.empty();
     $provinceSelect.append('<option value="">全部省份</option>');
     
     if (!riverBasin) {
         const initialProvinces = window.INITIAL_PROVINCES || [];
         initialProvinces.forEach(province => {
             $provinceSelect.append(`<option value="${province}">${province}</option>`);
         });
         if (currentProvince && initialProvinces.includes(currentProvince)) {
             $provinceSelect.val(currentProvince);
         }
         loadSites();
         return;
     }
     
     $.get('/api/forecast/provinces-by-basin', { river_basin: riverBasin }, function(res) {
         if (res.success && res.provinces && res.provinces.length > 0) {
             res.provinces.forEach(province => {
                 $provinceSelect.append(`<option value="${province}">${province}</option>`);
             });
             if (currentProvince && res.provinces.includes(currentProvince)) {
                 $provinceSelect.val(currentProvince);
             }
         } else {
             $provinceSelect.append('<option value="">该流域下无省份数据</option>');
         }
         loadSites();
     }).fail(function() {
         $provinceSelect.empty();
         $provinceSelect.append('<option value="">加载省份失败</option>');
     });
 }


/**
 * 加载站点列表
 */
function loadSites() {
     const province = $('#provinceSelect').val();
     const riverBasin = $('#riverBasinSelect').val();
     
     $.get('/api/forecast/sites-with-data', { province: province || '', river_basin: riverBasin || '' }, function(res) {
         if (res.success) {
             const $select = $('#siteSelect');
             $select.empty();
             
             if (res.data.length === 0) {
                 $select.append('<option value="-1">暂无符合条件的站点（需至少7个数据点）</option>');
             } else {
                 $select.append('<option value="-1">请选择站点</option>');
                 res.data.forEach(site => {
                     const dataInfo = site.data_count ? ` (${site.data_count}条数据)` : '';
                     $select.append(`<option value="${site.site_name}">${site.site_name}${dataInfo}</option>`);
                 });
             }
             
             // 手动触发change事件，更新预测按钮状态
             $select.trigger('change');
         }
     });
 }

/**
 * 站点选择变化时更新日期范围
 */
function updateDateRangeForSite(siteName) {
     if (!siteName || siteName === '-1') {
         return;
     }
     
     $.get('/api/forecast/data-range', { site_name: siteName }, function(res) {
         if (res.success) {
             $('#referenceDate').attr('min', res.min_date);
             $('#referenceDate').attr('max', res.max_date);
             // 设置默认值为最大日期
             $('#referenceDate').val(res.max_date);
         }
     });
}

/**
 * 显示加载中
 */
function showLoading() {
     $('#loadingIndicator').show();
     $('#emptyState').hide();
 }

/**
 * 动态播放历史数据
 */
function playHistoricalData() {
    let index = 0;
    const displayData = [];
    
    $('#chartTitle').text(`${$('#siteSelect').val()} - 总磷浓度时序图`);
    
    simulationTimer = setInterval(function() {
        if (index >= historicalData.length) {
            clearInterval(simulationTimer);
            // 播放完成后触发预测
            triggerPrediction();
            return;
        }
        
        displayData.push(historicalData[index]);
        updateChart(displayData, []);
        updateStats(displayData, []);
        
        index++;
    }, 100);  // 每100ms添加一个数据点
}

/**
 * 触发预测
 */
function triggerPrediction() {
    const siteName = $('#siteSelect').val();
    const lastData = historicalData[historicalData.length - 1];
    
    if (!lastData) return;
    
    showLoading();
    
    $.ajax({
        url: '/api/forecast/predict',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            site_name: siteName,
            reference_time: lastData.timestamp,
            window_hours: 24,
            forecast_hours: 4
        }),
        success: function(res) {
            hideLoading();
            
            if (res.success) {
                predictionData = res.predictions;
                updateChart(historicalData, predictionData);
                updateStats(historicalData, predictionData);
                updatePredictionTable(predictionData);
                
                // 检查预警
                if (res.alerts && res.alerts.length > 0) {
                    showAlert(res.alerts[0]);
                }
            }
        },
        error: function() {
            hideLoading();
        }
    });
}

/**
 * 开始实时仿真
 */
function startSimulation() {
    const siteName = $('#siteSelect').val();
    const scenario = $('#scenarioSelect').val();
    
    if (!siteName) {
        alert('请选择监测站点');
        return;
    }
    
    showLoading();
    stopSimulation();
    
    // 获取典型案例数据
    $.get('/api/forecast/typical-cases', { case_type: scenario }, function(res) {
        if (res.success && res.data.length > 0) {
            // 使用第一个案例的站点和时间获取连续数据
            const caseData = res.data[0];
            
            $.get('/api/forecast/simulation-data', {
                site_name: caseData.site_name,
                start_time: caseData.timestamp,
                hours: 28  // 24小时历史 + 4小时预测
            }, function(simRes) {
                hideLoading();
                
                if (simRes.success && simRes.data.length > 0) {
                    simulationData = simRes.data;
                    runSimulation();
                } else {
                    alert('获取仿真数据失败');
                }
            });
        } else {
            hideLoading();
            alert('未找到典型案例数据');
        }
    });
}

/**
 * 运行仿真
 */
function runSimulation() {
    simulationIndex = 0;
    historicalData = [];
    predictionData = [];
    
    $('#chartTitle').text(`实时仿真 - 总磷浓度监测`);
    
    simulationTimer = setInterval(function() {
        if (simulationIndex >= simulationData.length) {
            clearInterval(simulationTimer);
            return;
        }
        
        // 将历史时间映射为当前时间
        const dataPoint = {...simulationData[simulationIndex]};
        const now = new Date();
        now.setMinutes(now.getMinutes() - (simulationData.length - simulationIndex) * 15);
        dataPoint.timestamp = now.toISOString();
        
        historicalData.push(dataPoint);
        
        // 当积累够24小时数据（6个点，假设4小时间隔）时触发预测
        if (historicalData.length >= 6 && historicalData.length % 3 === 0) {
            generateSimulationPrediction();
        }
        
        updateChart(historicalData, predictionData);
        updateStats(historicalData, predictionData);
        
        simulationIndex++;
    }, 1000);  // 每秒添加一个数据点
}

/**
 * 生成仿真预测
 */
function generateSimulationPrediction() {
    // 简单的趋势外推
    const recentData = historicalData.slice(-6);
    const tpTrend = recentData.map(d => d.total_phosphorus);
    const avgTrend = (tpTrend[tpTrend.length - 1] - tpTrend[0]) / tpTrend.length;

    predictionData = [];
    const lastValue = tpTrend[tpTrend.length - 1];
    const lastTime = new Date(historicalData[historicalData.length - 1].timestamp);

    for (let i = 1; i <= 4; i++) {
        const predTime = new Date(lastTime.getTime() + i * 60 * 60 * 1000);
        const predValue = Math.max(0, lastValue + avgTrend * i + (Math.random() - 0.5) * 0.01);

        predictionData.push({
            timestamp: predTime.toISOString(),
            total_phosphorus: predValue,
            is_prediction: true
        });
    }

    updatePredictionTable(predictionData);

    // 检查是否需要预警
    const maxPred = Math.max(...predictionData.map(d => d.total_phosphorus));
    if (maxPred > ALERT_THRESHOLD) {
        const exceedIndex = predictionData.findIndex(d => d.total_phosphorus > ALERT_THRESHOLD);
        showAlert({
            level: maxPred > DANGER_THRESHOLD ? 'danger' : 'warning',
            message: `预计 ${exceedIndex + 1} 小时后总磷将超标`,
            predicted_value: maxPred,
            threshold: ALERT_THRESHOLD
        });
    }
}

/**
 * 开始预测
 */
function startPrediction() {
    const siteName = $('#siteSelect').val();
    const referenceDate = $('#referenceDate').val();
    const forecastSteps = parseInt($('#forecastSteps').val());
    
    if (!siteName || siteName === '-1') {
        showErrorMessage('请选择监测站点');
        return;
    }
    
    if (!referenceDate) {
        showErrorMessage('请选择观测日期');
        return;
    }
    
    showLoading();
    stopSimulation();
    
    // 将观测日期转换为ISO格式
    const referenceTime = new Date(referenceDate);
    referenceTime.setHours(23, 59, 59, 0); // 假设观测日期是整天的结束时间
    
    // 调用预测API
    $.ajax({
        url: '/api/forecast/predict',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            site_name: siteName,
            reference_time: referenceTime.toISOString(),
            window_hours: 24, // 使用过去24小时的数据
            forecast_hours: forecastSteps
        }),
        success: function(res) {
            hideLoading();
            
            if (res.success) {
                // 获取历史数据和预测数据
                historicalData = res.historical || [];
                predictionData = res.predictions || [];
                
                // 更新图表
                updateChart(historicalData, predictionData);
                
                // 更新统计信息（传递模型信息）
                updateStats(historicalData, predictionData, res.model_used || 'Unknown');
                
                // 更新预测表格
                updatePredictionTable(predictionData);
                
                // 显示预警（如果需要）
                if (res.alerts && res.alerts.length > 0) {
                    showAlert(res.alerts[0]);
                } else {
                    $('#alertBox').fadeOut();
                }
                
                // 显示主内容
                $('#mainContent').show();
                $('#emptyState').hide();
            } else {
                showErrorMessage(res.message || '预测失败，请重试');
                $('#mainContent').hide();
                $('#emptyState').show();
            }
        },
        error: function(xhr, status, error) {
            hideLoading();
            console.error('预测失败:', error);
            
            let errorMsg = '预测失败，请重试';
            if (xhr.responseJSON && xhr.responseJSON.detail) {
                errorMsg = xhr.responseJSON.detail;
            } else if (xhr.status === 0) {
                errorMsg = '网络连接失败，请检查网络';
            } else if (xhr.status === 500) {
                errorMsg = '服务器错误，请稍后重试';
            }
            
            showErrorMessage(errorMsg);
        }
    });
}

/**
 * 显示错误消息
 */
function showErrorMessage(message) {
    // 使用Bootstrap的toast或alert显示错误
    const alertHtml = `
        <div class="alert alert-danger alert-dismissible fade show" role="alert" style="position: fixed; top: 80px; right: 20px; z-index: 9999; min-width: 300px;">
            <i class="bi bi-exclamation-triangle-fill me-2"></i>
            <strong>错误：</strong> ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        </div>
    `;
    $('body').append(alertHtml);
    
    // 3秒后自动关闭
    setTimeout(function() {
        $('.alert-danger').fadeOut(function() {
            $(this).remove();
        });
    }, 5000);
}

/**
 * 停止仿真
 */
function stopSimulation() {
    if (simulationTimer) {
        clearInterval(simulationTimer);
        simulationTimer = null;
    }
}

/**
 * 更新图表
 */
function updateChart(historical, predictions) {
    // 检查图表对象是否存在
    if (!forecastChart) {
        console.error('forecastChart is not initialized!');
        return;
    }
    
    // 检查数据是否为空
    if (!historical || historical.length === 0) {
        forecastChart.setOption({
            title: {
                text: '暂无数据',
                left: 'center',
                top: 'center',
                textStyle: { color: '#666', fontSize: 14 }
            }
        });
        return;
    }
    
    const allData = [...historical];
    const predData = predictions.map(p => ({
        ...p,
        is_prediction: true
    }));
    
    // 准备数据
    const xData = allData.map(d => formatTime(d.timestamp));
    const yData = allData.map(d => d.total_phosphorus);

    const predXData = predData.map(d => formatTime(d.timestamp));
    const predYData = predData.map(d => d.total_phosphorus);
    
    // 合并X轴
    const allXData = [...xData, ...predXData];
    
    const option = {
        tooltip: {
            trigger: 'axis',
            formatter: function(params) {
                let result = params[0].name + '<br/>';
                params.forEach(p => {
                    const isPred = p.seriesName.includes('预测');
                    result += `${p.marker} ${p.seriesName}: <b>${p.value?.toFixed(4) || '--'}</b> mg/L`;
                    if (isPred) result += ' (预测)';
                    result += '<br/>';
                });
                return result;
            }
        },
        legend: {
            data: ['历史数据', '预测数据'],
            textStyle: { color: '#495057' }
        },
        grid: {
            left: '3%',
            right: '4%',
            bottom: '3%',
            top: '15%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            data: allXData,
            axisLabel: {
                rotate: 45,
                interval: Math.floor(allXData.length / 10)
            }
        },
        yAxis: {
            type: 'value',
            name: '总磷 (mg/L)',
            nameTextStyle: { color: '#495057' }
        },
        series: [
            {
                name: '历史数据',
                type: 'line',
                data: yData,
                smooth: true,
                symbol: 'circle',
                symbolSize: 6,
                lineStyle: { color: '#0d6efd', width: 2 },
                itemStyle: { color: '#0d6efd' },
                areaStyle: {
                    color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        { offset: 0, color: 'rgba(13, 110, 253, 0.2)' },
                        { offset: 1, color: 'rgba(13, 110, 253, 0.02)' }
                    ])
                }
            },
            {
                name: '预测数据',
                type: 'line',
                data: [...new Array(yData.length).fill(null), ...predYData],
                smooth: true,
                symbol: 'diamond',
                symbolSize: 8,
                lineStyle: { color: '#ffc107', width: 2, type: 'dashed' },
                itemStyle: { color: '#ffc107' }
            },
            {
                name: '预警线',
                type: 'line',
                markLine: {
                    silent: true,
                    symbol: 'none',
                    data: [
                        {
                            yAxis: ALERT_THRESHOLD,
                            lineStyle: { color: '#ffc107', type: 'dashed', width: 2 },
                            label: { formatter: '警戒线 {c}', color: '#c69500' }
                        },
                        {
                            yAxis: DANGER_THRESHOLD,
                            lineStyle: { color: '#dc3545', type: 'dashed', width: 2 },
                            label: { formatter: '危险线 {c}', color: '#dc3545' }
                        }
                    ]
                }
            }
        ]
    };
    
    forecastChart.setOption(option, true);
    
    // 强制图表重新计算尺寸（解决图表容器在隐藏状态下初始化导致的尺寸问题）
    setTimeout(function() {
        forecastChart.resize();
    }, 100);
}

/**
 * 格式化时间
 */
function formatTime(timestamp) {
    if (!timestamp) return '';
    const date = new Date(timestamp);
    return `${(date.getMonth() + 1).toString().padStart(2, '0')}-${date.getDate().toString().padStart(2, '0')} ${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`;
}

/**
 * 更新统计信息
 */
function updateStats(historical, predictions, modelUsed) {
    $('#statDataPoints').text(historical.length);

    if (historical.length > 0) {
        const lastValue = historical[historical.length - 1].total_phosphorus;
        $('#statCurrentValue').text(lastValue?.toFixed(4) || '--');
    }

    if (predictions.length > 0) {
        const maxPred = Math.max(...predictions.map(d => d.total_phosphorus));
        $('#statPredictedMax').text(maxPred.toFixed(4));
    }
}

/**
 * 重置统计信息
 */
function resetStats() {
    $('#statDataPoints').text('--');
    $('#statCurrentValue').text('--');
    $('#statPredictedMax').text('--');
    $('#statStatus').text('安全');
    $('#alertBox').hide();
    
    $('#predictionTable tbody').html('<tr><td colspan="4" class="text-center text-muted">暂无预测数据</td></tr>');
}

/**
 * 更新预测表格
 */
function updatePredictionTable(predictions) {
     const $tbody = $('#predictionTable tbody');
     $tbody.empty();
     
     if (!predictions || predictions.length === 0) {
         $tbody.html('<tr><td colspan="4" class="text-center text-muted">暂无预测数据</td></tr>');
         return;
     }
     
     predictions.forEach((pred, index) => {
         const status = pred.total_phosphorus > DANGER_THRESHOLD ?
             '<span class="badge bg-danger">危险</span>' :
             pred.total_phosphorus > ALERT_THRESHOLD ?
             '<span class="badge bg-warning">警告</span>' :
             '<span class="badge bg-success">正常</span>';

         const stepInfo = pred.step ? `第 ${pred.step} 步` : `第 ${index + 1} 步`;

         $tbody.append(`
             <tr>
                 <td>${formatTime(pred.timestamp)}</td>
                 <td>${pred.total_phosphorus.toFixed(4)}</td>
                 <td>${stepInfo}</td>
                 <td>${status}</td>
             </tr>
         `);
     });
     
     // 更新预测趋势图
     updatePredictionTrendChart(predictions);
 }

/**
 * 显示典型预警案例列表
 */
function displayTypicalCases(candidates) {
     const $list = $('#typicalCasesList');
     $list.empty();
     
     if (candidates.length === 0) {
         $list.append('<div class="list-group-item text-center text-muted">暂无符合条件的案例</div>');
         return;
     }
     
     candidates.forEach((candidate, index) => {
         const gapPercent = ((candidate.gap_to_threshold / candidate.threshold) * 100).toFixed(1);
         const html = `
             <div class="list-group-item list-group-item-action" style="cursor: pointer;">
                 <div class="d-flex justify-content-between align-items-start">
                     <div>
                         <h6 class="mb-1">
                             <i class="bi bi-pin-map me-2"></i>${escapeHtml(candidate.site_name)}
                         </h6>
                         <p class="mb-1 small text-muted">
                             <i class="bi bi-geo-alt me-1"></i>${escapeHtml(candidate.province)} - ${escapeHtml(candidate.river_basin)}
                         </p>
                         <p class="mb-0 small">
                             <span class="badge bg-warning">当前值: ${candidate.total_phosphorus.toFixed(4)} mg/L</span>
                             <span class="badge bg-info ms-2">距警戒线: ${candidate.gap_to_threshold.toFixed(4)} mg/L (${gapPercent}%)</span>
                             <span class="badge bg-secondary ms-2">数据点: ${candidate.data_count}</span>
                         </p>
                     </div>
                     <button class="btn btn-sm btn-outline-primary" onclick="predictWarningCase('${escapeHtml(candidate.site_name)}')">
                         <i class="bi bi-play-circle me-1"></i>预测
                     </button>
                 </div>
             </div>
         `;
         $list.append(html);
     });
 }

/**
 * HTML转义防止XSS
 */
function escapeHtml(text) {
     if (!text) return '';
     const div = document.createElement('div');
     div.textContent = text;
     return div.innerHTML;
 }

/**
 * 显示预警
 */
function showAlert(alert) {
    const isWarning = alert.level === 'warning';
    
    $('#alertBox')
        .removeClass('warning')
        .addClass(isWarning ? 'warning' : '')
        .fadeIn();
    
    $('#alertTitle').text(`⚠️ 预警：${alert.message}`);
    $('#alertValue').text(alert.predicted_value.toFixed(4));
    $('#alertThreshold').text(alert.threshold);
    
    // 更新图标颜色
    $('.alert-icon i').removeClass('text-danger text-warning')
        .addClass(isWarning ? 'text-warning' : 'text-danger');
}

/**
 * 更新预测趋势图
 */
function updatePredictionTrendChart(predictions) {
    // 检查图表对象是否存在
    if (!predictionTrendChart) {
        console.error('predictionTrendChart is not initialized!');
        return;
    }
    
    if (!predictions || predictions.length === 0) {
        predictionTrendChart.setOption({
            title: {
                text: '暂无预测数据',
                left: 'center',
                top: 'center',
                textStyle: { color: '#666', fontSize: 14 }
            }
        });
        return;
    }
    
    const xData = predictions.map((p, i) => `步骤 ${p.step || (i + 1)}`);
    const yData = predictions.map(p => p.total_phosphorus);

    const option = {
        tooltip: {
            trigger: 'axis',
            formatter: function(params) {
                const p = params[0];
                const pred = predictions[p.dataIndex];
                return `${p.name}<br/>` +
                       `预测时间: ${formatTime(pred.timestamp)}<br/>` +
                       `总磷浓度: <b>${p.value.toFixed(4)}</b> mg/L`;
            }
        },
        grid: {
            left: '10%',
            right: '10%',
            bottom: '15%',
            top: '10%',
            containLabel: true
        },
        xAxis: {
            type: 'category',
            data: xData,
            axisLabel: {
                color: '#495057',
                rotate: 0
            }
        },
        yAxis: {
            type: 'value',
            name: '总磷 (mg/L)',
            nameTextStyle: { color: '#495057' },
            axisLabel: { color: '#495057' }
        },
        series: [
            {
                name: '预测值',
                type: 'bar',
                data: yData.map(v => ({
                    value: v,
                    itemStyle: {
                        color: v > DANGER_THRESHOLD ? '#dc3545' : 
                               v > ALERT_THRESHOLD ? '#ffc107' : '#198754'
                    }
                })),
                barWidth: '60%',
                label: {
                    show: true,
                    position: 'top',
                    color: '#495057',
                    formatter: '{c}'
                }
            },
            {
                name: '预警线',
                type: 'line',
                markLine: {
                    silent: true,
                    symbol: 'none',
                    data: [
                        {
                            yAxis: ALERT_THRESHOLD,
                            lineStyle: { color: '#ffc107', type: 'dashed', width: 2 },
                            label: { formatter: '警戒 {c}', color: '#c69500', position: 'end' }
                        },
                        {
                            yAxis: DANGER_THRESHOLD,
                            lineStyle: { color: '#dc3545', type: 'dashed', width: 2 },
                            label: { formatter: '危险 {c}', color: '#dc3545', position: 'end' }
                        }
                    ]
                }
            }
        ]
    };
    
    predictionTrendChart.setOption(option, true);
    
    // 强制图表重新计算尺寸
    setTimeout(function() {
        predictionTrendChart.resize();
    }, 100);
}

/**
 * 隐藏加载中
 */
function hideLoading() {
     $('#loadingIndicator').hide();
 }

/**
 * 加载典型预警案例
 */
function loadTypicalCases() {
    console.log('loadTypicalCases called');
    const province = $('#provinceSelect').val();
    const riverBasin = $('#riverBasinSelect').val();
    
    console.log('Province:', province, 'River Basin:', riverBasin);
    
    $.ajax({
        url: '/api/forecast/warning-candidates',
        method: 'GET',
        data: {
            province: province || undefined,
            river_basin: riverBasin || undefined,
            limit: 20
        },
        success: function(res) {
            console.log('API Response:', res);
            if (res.success && res.candidates.length > 0) {
                displayTypicalCases(res.candidates);
                // 使用 Bootstrap 5 的方式初始化模态框
                const modalElement = document.getElementById('typicalCasesModal');
                if (modalElement) {
                    const modal = new bootstrap.Modal(modalElement);
                    modal.show();
                } else {
                    console.error('Modal element not found');
                    alert('模态框加载失败');
                }
            } else {
                alert('未找到典型预警案例，请尝试其他筛选条件');
            }
        },
        error: function(xhr, status, error) {
            console.error('API Error:', error, xhr);
            alert('加载典型案例失败: ' + error);
        }
    });
}

/**
 * 显示典型预警案例列表
 */
function displayTypicalCases(candidates) {
    const $list = $('#typicalCasesList');
    $list.empty();
    
    candidates.forEach((candidate, index) => {
        const gapPercent = ((candidate.gap_to_threshold / candidate.threshold) * 100).toFixed(1);
        const html = `
            <div class="list-group-item list-group-item-action" style="cursor: pointer;">
                <div class="d-flex justify-content-between align-items-start">
                    <div>
                        <h6 class="mb-1">
                            <i class="bi bi-pin-map me-2"></i>${candidate.site_name}
                        </h6>
                        <p class="mb-1 small text-muted">
                            <i class="bi bi-geo-alt me-1"></i>${candidate.province} - ${candidate.river_basin}
                        </p>
                        <p class="mb-0 small">
                            <span class="badge bg-warning">当前值: ${candidate.total_phosphorus.toFixed(4)} mg/L</span>
                            <span class="badge bg-info ms-2">距警戒线: ${candidate.gap_to_threshold.toFixed(4)} mg/L (${gapPercent}%)</span>
                            <span class="badge bg-secondary ms-2">数据点: ${candidate.data_count}</span>
                        </p>
                    </div>
                    <button class="btn btn-sm btn-outline-primary" onclick="predictWarningCase('${candidate.site_name}')">
                        <i class="bi bi-play-circle me-1"></i>预测
                    </button>
                </div>
            </div>
        `;
        $list.append(html);
    });
}

/**
 * 预测典型预警案例
 */
function predictWarningCase(siteName) {
      const modal = bootstrap.Modal.getInstance(document.getElementById('typicalCasesModal'));
      if (modal) modal.hide();
      
      showLoading();
      
      $.ajax({
          url: '/api/forecast/predict-warning-case?site_name=' + encodeURIComponent(siteName) + '&forecast_hours=12',
          method: 'POST',
          success: function(res) {
              hideLoading();
              
              if (res.success) {
                  historicalData = res.historical || [];
                  predictionData = res.predictions || [];
                  
                  $('#mainContent').show();
                  $('#emptyState').hide();
                  
                  updateChart(historicalData, predictionData);
                  updateStats(historicalData, predictionData, res.model_used);
                  updatePredictionTable(predictionData);
                  
                  $('#chartTitle').text(siteName + ' - 总磷浓度时序预测图');
                  
                  if (res.alerts && res.alerts.length > 0) {
                      showAlert(res.alerts[0]);
                  } else {
                      $('#alertBox').fadeOut();
                  }
              } else {
                  showErrorMessage(res.message || '预测失败');
              }
          },
          error: function(xhr, status, error) {
              hideLoading();
              console.error('预测失败:', error);
              console.error('Response:', xhr.responseText);
              showErrorMessage('预测请求失败，请稍后重试');
          }
      });
  }
