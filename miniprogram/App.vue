<script>
import { cleanLocalCopies } from '@/utils/localFiles'
export default {
  onLaunch() {
    cleanLocalCopies()
  }
}
</script>

<style>
@import './theme/generated/themes.scss';
@import './theme/components.css';
@import './theme/dashboard.css';
@import './theme/workbench.css';
@import './theme/resolutions.css';
@import './theme/mobile.css';
page { --dialog-backdrop: rgba(15, 17, 26, .56); background: var(--bg); color: var(--text); font-size: 14px; line-height: 1.6; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-lg); padding: 16px; margin: 12px; box-shadow: var(--inset-highlight, none), var(--shadow-rest, var(--shadow)); }
.page-head { padding: 12px 14px; margin: 12px; background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-lg); }
.page-eyebrow { font-size: 22rpx; font-weight: 600; letter-spacing: .12em; text-transform: uppercase; color: var(--accent-text); }
.page-title { font-size: 22px; line-height: 1.4; font-weight: 700; color: var(--text); }
.page-desc { font-size: 13px; color: var(--muted); margin-top: 6px; }
.card-head { display: flex; align-items: center; justify-content: space-between; gap: 12rpx; margin-bottom: 20rpx; }
.home-manage { display: flex; flex-direction: column; gap: 8rpx; }
.home-manage-item { display: flex; align-items: center; gap: 20rpx; padding: 20rpx 16rpx; min-height: 104rpx; border-radius: var(--radius-md); background: transparent; border: 0; text-align: left; line-height: 1.4; }
.home-manage-item::after { border: 0; }
.home-manage-item::before { content: ""; width: 56rpx; height: 56rpx; border-radius: 50%; background: var(--glass); border: 2rpx solid var(--border-strong, var(--line)); flex: none; }
.home-manage-item:active { background: var(--surface-tint, var(--glass)); }
.home-manage-text { display: flex; flex-direction: column; gap: 4rpx; min-width: 0; }
.home-manage-title { font-size: 28rpx; font-weight: 600; color: var(--text); }
.home-manage-sub { font-size: 22rpx; color: var(--muted); }
.home-manage-arrow { margin-left: auto; color: var(--muted); }
.home-empty { display: flex; flex-direction: column; align-items: center; gap: 8rpx; padding: 8rpx 0 16rpx; }
.title { font-size: 17px; line-height: 1.45; font-weight: 650; margin-bottom: 8px; }
.muted { color: var(--muted); font-size: 13px; }
.row { display: flex; gap: 16rpx; align-items: center; flex-wrap: wrap; }
.btn {
  display: flex; align-items: center; justify-content: center;
  min-height: 88rpx; padding: 0 24rpx; box-sizing: border-box;
  background: var(--mp-button-primary-fill, var(--accent-bg)); color: var(--on-accent);
  border: 1px solid transparent; border-radius: var(--radius-btn);
  box-shadow: var(--mp-button-primary-shadow, none);
  font-size: 28rpx; font-weight: 600; line-height: 1.4;
}
.btn::after { border: 0; }
.btn--secondary, .btn--danger, .btn[disabled] { box-shadow: none; }
.btn--secondary { background: var(--surface); color: var(--text); border-color: var(--border-strong, var(--line)); }
.btn--danger { background: var(--danger-bg); color: var(--danger); border-color: var(--danger); }
.btn--compact { display: inline-flex; min-height: 64rpx; padding: 0 18rpx; font-size: 24rpx; }
.btn[disabled] { background: var(--glass); color: var(--muted); border-color: var(--line); }
.field { border: 1px solid var(--line); border-radius: var(--radius-sm); padding: 16rpx; color: var(--text); background: var(--surface); min-height: 44px; box-sizing: border-box; }
.list-item { padding: 16rpx 0; border-bottom: 1px solid var(--line); }
.mt-16 { margin-top: 16rpx; }
.muted-gap { margin-left: 12rpx; }
.tag { display: inline-flex; align-items: center; gap: 8rpx; padding: 2rpx 16rpx; border-radius: 999px; font-size: 22rpx; color: var(--muted); background: var(--glass); }
.tag-dot { width: 12rpx; height: 12rpx; border-radius: 50%; background: currentColor; }
.tag.is-success { color: var(--success); background: var(--success-bg); }
.tag.is-warning { color: var(--warning); background: var(--warning-bg); }
.tag.is-danger { color: var(--danger); background: var(--danger-bg); }
.chip { display: inline-block; font-size: 22rpx; padding: 4rpx 20rpx; border-radius: 999px; border: 1px solid var(--line); background: var(--glass); }
.home-hero { position: relative; overflow: hidden; min-height: 180px; display: flex; flex-direction: column; justify-content: space-between; gap: 28px; background: var(--hero); color: var(--on-hero); }
.home-identity { display: inline-flex; align-items: center; flex-wrap: wrap; padding: 7px 18px; border: 1px solid var(--weather-line); border-radius: var(--weather-radius, 999px); background: var(--weather-panel); }
/* Hero 内指标条：--glass 在浅色风格下接近白色，与 --on-hero 白字叠成“白条”，这里改用低透明白底 + 前景色 */
.home-hero .chip { background: rgba(255,255,255,.16); border-color: rgba(255,255,255,.32); color: var(--on-hero); }
.home-hero-scan { display: none; }
.home-hero-main { position: relative; }
.home-greeting { font-size: 44rpx; font-weight: 700; margin: 8rpx 0; }
.home-meta { margin: 4rpx 0 16rpx; }
.hero .muted { color: var(--on-hero); }
.home-metrics { display: flex; flex-wrap: wrap; gap: 12rpx; }
.home-stats { display: grid; grid-template-columns: repeat(2, 1fr); }
.home-stats .card { margin: 12rpx 24rpx; }
.stat-value { font-size: 40rpx; font-weight: 700; margin-top: 8rpx; }
.home-quick { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16rpx; margin: 24rpx; }
.home-q { position: relative; display: flex; flex-direction: column; justify-content: flex-end; gap: 8rpx; min-height: 120rpx; padding: 20rpx; background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-lg); }
.home-q-key { display: none; font-size: 20rpx; color: var(--muted); font-family: var(--mono); }
.home-q-label { font-size: 28rpx; font-weight: 600; color: var(--text); }
.home-poll-title { font-size: 32rpx; line-height: 1.5; }
.res-card { display: block; }
.res-idx { font-size: 20rpx; color: var(--muted); font-family: var(--mono); margin-bottom: 8rpx; }
.res-title { font-size: 30rpx; font-weight: 650; }
.vote-bar { display: flex; height: 12rpx; overflow: hidden; border-radius: 999px; background: var(--glass); margin: 16rpx 0 8rpx; }
.vote-agree { height: 100%; background: var(--accent); }
.vote-disagree { height: 100%; background: var(--danger); }
.vote-abstain { height: 100%; background: var(--muted); opacity: 0.5; }
.vote-legend { display: flex; gap: 24rpx; font-size: 22rpx; color: var(--muted); }
.res-foot { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8rpx; font-size: 22rpx; color: var(--muted); margin-top: 12rpx; }
.mode-tag { margin-left: 8rpx; padding: 2rpx 14rpx; border-radius: 999px; border: 1px solid var(--line); font-size: 20rpx; }
.type-cards { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16rpx; margin-bottom: 16rpx; }
.type-card { padding: 20rpx; min-height: 88rpx; background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-md); }
.type-card.is-selected { border-color: var(--accent); }
.type-card-title { font-size: 28rpx; font-weight: 650; color: var(--text); }
.money-input { display: flex; align-items: center; gap: 16rpx; height: 128rpx; padding: 0 24rpx; background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-md); }
.money-cur { font-size: 44rpx; font-weight: 700; color: var(--muted); }
.money-field { flex: 1; font-size: 56rpx; font-weight: 700; color: var(--text); font-family: var(--mono); }
.field-count { text-align: right; }
.claim-steps { margin-top: 16rpx; }
.theme-option { display: flex; flex-direction: column; align-items: center; gap: 8rpx; padding: 16rpx 20rpx; min-height: 88rpx; border: 2px solid var(--line); border-radius: var(--radius-md); background: var(--surface); }
.theme-option.is-selected { border-color: var(--accent); }
.theme-swatch { display: flex; width: 120rpx; height: 40rpx; border-radius: 8rpx; overflow: hidden; }
.theme-swatch view { flex: 1; }
.theme-name { font-size: 26rpx; color: var(--text); }
</style>
