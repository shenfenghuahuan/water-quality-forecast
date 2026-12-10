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
});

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
        const siteValue = $(this).val();
        const isSiteSelected = siteValue !== '' && siteValue !== '-1';
        const $predictBtn = $('#startPredictBtn');
        $predictBtn.prop('disabled', !isSiteSelected);
    });
    
    // 开始预测
    $('#startPredictBtn').click(function(e) {
        if ($(this).prop('disabled')) {
            e.preventDefault();
            return;
        }
        startPrediction();
    });
    
    // 典型预警案例按钮
    $('#showTypicalCasesBtn').click(function() {
        loadTypicalCases();
    });
    
    // 关闭预警
    $('#dismissAlert').click(function() {
        $('#alertBox').fadeOut();
    });
}

/**
 * 加载典型预警案例
 */
function loadTypicalCases() {
    const province = $('#provinceSelect').val();
    const riverBasin = $('#riverBasinSelect').val();
    
    $.get('/api/forecast/warning-candidates', {
        province: province || undefined,
        river_basin: riverBasin || undefined,
        limit: 20
    }, function(res) {
        if (res.success && res.candidates && res.candidates.length > 0) {
            displayTypicalCases(res.candidates);
            const modal = new bootstrap.Modal(document.getElementById('typicalCasesModal'));
            modal.show();
        } else {
            alert('未找到典型预警案例，请尝试其他筛选条件');
        }
    }).fail(function() {
        alert('加载典型案例失败，请检查网络连接');
    });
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
 * 预测典型预警案例
 */
function predictWarningCase(siteName) {
    const modal = bootstrap.Modal.getInstance(document.getElementById('typicalCasesModal'));
    if (modal) modal.hide();
    
    showLoading();
    
    $.ajax({
        url: '/api/forecast/predict-warning-case',
        method: 'POST',
        data: {
            site_name: siteName,
            forecast_hours: 12
        },
        success: function(res) {
            hideLoading();
            
            if (res.success) {
                historicalData = res.historical;
                predictionData = res.predictions;
                
                $('#mainContent').show();
                $('#emptyState').hide();
                
                updateChart(historicalData, predictionData);
                updateStats(historicalData, predictionData);
                updatePredictionTable(predictionData);
                
                $('#chartTitle').text(`${siteName} - 总磷浓度时序预测图`);
                $('#statModelUsed').text(res.model_used || 'RandomForest');
                
                if (res.alerts && res.alerts.length > 0) {
                    showAlert(res.alerts[0]);
                }
            } else {
                alert(res.message || '预测失败');
            }
        },
        error: function() {
            hideLoading();
            alert('预测请求失败，请稍后重试');
        }
    });
}
