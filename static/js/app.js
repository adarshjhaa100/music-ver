const { h, Component, render } = window;
const html = window.html;

class App extends Component {
    constructor() {
        super();
        this.state = {
            history: [],
            files: [],
            activeTab: 'diff',
            consoleOutput: 'Ready...',
            loading: false,
            // Form states
            diffOldFile: '',
            diffNewFile: '',
            versionName: '',
            deepAnalysis: false, // Default false
            separateFile: '',
            separateModel: 'umxhq',
            revertCommit: '',
            // Modal state,
            // Modal state
            selectedCommitDetails: null,
            showModal: false
        };
    }

    componentDidMount() {
        this.fetchHistory();
        this.fetchFiles();
        this.interval = setInterval(() => this.fetchHistory(), 5000); // Auto-refresh history
    }

    componentWillUnmount() {
        clearInterval(this.interval);
    }

    async fetchHistory() {
        try {
            const res = await fetch('/api/history');
            const history = await res.json();
            this.setState({ history });
        } catch (e) {
            console.error(e);
        }
    }

    async handleCommitClick(hash) {
        this.setState({ loading: true });
        try {
            const res = await fetch(`/api/commit/${hash}`);
            const data = await res.json();
            this.setState({ selectedCommitDetails: data, showModal: true });
        } catch (e) {
            this.log(`Error fetching commit details: ${e}`);
        }
        this.setState({ loading: false });
    }

    closeModal() {
        this.setState({ showModal: false, selectedCommitDetails: null });
    }

    async fetchFiles() {
        try {
            const res = await fetch('/api/files');
            const files = await res.json();
            this.setState({ files });
            // Set defaults if empty
            if (files.length > 0) {
                this.setState({
                    diffOldFile: files[0],
                    diffNewFile: files.length > 1 ? files[1] : files[0],
                    separateFile: files[0]
                });
            }
        } catch (e) {
            console.error(e);
        }
    }

    log(msg) {
        this.setState(prev => ({ consoleOutput: prev.consoleOutput + '\n> ' + msg }));
    }

    async handleDiff(e) {
        e.preventDefault();
        this.setState({ loading: true });
        this.log(`Running Diff: ${this.state.diffOldFile} vs ${this.state.diffNewFile}...`);

        try {
            const res = await fetch('/api/diff', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    old_file: this.state.diffOldFile,
                    new_file: this.state.diffNewFile,
                    version: this.state.versionName || `v_${Date.now()}`,
                    deep_analysis: this.state.deepAnalysis
                })
            });
            const data = await res.json();
            if (data.status === 'success') {
                this.log(`Diff complete! Commit info saved.`);
                this.fetchHistory();
            } else {
                this.log(`Error: ${data.error}`);
            }
        } catch (err) {
            this.log(`Request failed: ${err}`);
        }
        this.setState({ loading: false });
    }

    async handleSeparate(e) {
        e.preventDefault();
        this.setState({ loading: true });
        this.log(`Separating stems for: ${this.state.separateFile} (Model: ${this.state.separateModel})...`);

        try {
            const res = await fetch('/api/separate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    input_file: this.state.separateFile,
                    model: this.state.separateModel
                })
            });
            const data = await res.json();
            if (data.status === 'success') {
                this.log(`Separation complete! Stems at: ${data.output_path}`);
            } else {
                this.log(`Error: ${data.error}`);
            }
        } catch (err) {
            this.log(`Request failed: ${err}`);
        }
        this.setState({ loading: false });
    }

    async handleRevert(e) {
        e.preventDefault();
        this.setState({ loading: true });
        this.log(`Reverting commit: ${this.state.revertCommit}...`);

        try {
            const res = await fetch('/api/revert', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    commit: this.state.revertCommit,
                    output_path: 'restored.wav'
                })
            });
            const data = await res.json();
            if (data.status === 'success') {
                this.log(`Reverted file saved to: ${data.output_path}`);
            } else {
                this.log(`Error: ${data.error}`);
            }
        } catch (err) {
            this.log(`Request failed: ${err}`);
        }
        this.setState({ loading: false });
    }

    render() {
        const { history, files, activeTab, consoleOutput, loading, showModal, selectedCommitDetails } = this.state;

        return html`
            <div class="grid">
                <!-- Left Sidebar: History -->
                <div class="sidebar">
                    <header>
                        <h1>Remix Readiness</h1>
                    </header>
                    <div class="card">
                        <h2>Commit History</h2>
                        <div class="history-list">
                            ${history.length === 0 ? html`<p style="color:#666; padding:1rem">No commits yet.</p>` : ''}
                            ${history.map(item => html`
                                <div class="history-item">
                                    <div class="commit-hash" onClick=${() => this.handleCommitClick(item.hash)} style="cursor:pointer" title="View Report">
                                        ${item.hash.substring(0, 7)}
                                    </div>
                                    <div class="commit-msg">${item.message}</div>
                                    <div class="commit-meta">
                                        ${new Date(item.timestamp * 1000).toLocaleString()} • ${item.version}
                                    </div>
                                    <div style="margin-top:0.5rem">
                                        <button class="btn" style="padding:0.2rem 0.5rem; font-size:0.8rem; width:auto" onClick=${(e) => { e.stopPropagation(); this.setState({ revertCommit: item.hash, activeTab: 'revert' }); }}>
                                            Revert to this
                                        </button>
                                    </div>
                                </div>
                            `)}
                        </div>
                    </div>
                </div>

                <!-- Main Content -->
                <div class="main">
                    <div class="card">
                        <div class="tabs">
                            <div class=${`tab ${activeTab === 'diff' ? 'active' : ''}`} onClick=${() => this.setState({ activeTab: 'diff' })}>Diff Audio</div>
                            <div class=${`tab ${activeTab === 'separate' ? 'active' : ''}`} onClick=${() => this.setState({ activeTab: 'separate' })}>Separate Stems</div>
                            <div class=${`tab ${activeTab === 'revert' ? 'active' : ''}`} onClick=${() => this.setState({ activeTab: 'revert' })}>Revert</div>
                        </div>

                        ${activeTab === 'diff' && html`
                            <form onSubmit=${this.handleDiff.bind(this)}>
                                <label>Old Version (Original)</label>
                                <select value=${this.state.diffOldFile} onChange=${e => this.setState({ diffOldFile: e.target.value })}>
                                    ${files.map(f => html`<option value=${f}>${f}</option>`)}
                                </select>

                                <label>New Version (Remix)</label>
                                <select value=${this.state.diffNewFile} onChange=${e => this.setState({ diffNewFile: e.target.value })}>
                                    ${files.map(f => html`<option value=${f}>${f}</option>`)}
                                </select>
                                
                                <label>Version Name (Optional)</label>
                                <input type="text" placeholder="e.g. v1_draft_mix" value=${this.state.versionName} onInput=${e => this.setState({ versionName: e.target.value })} />

                                <div style="margin-bottom: 1rem; display: flex; align-items: center;">
                                    <input type="checkbox" id="chkDeep" checked=${this.state.deepAnalysis} onChange=${e => this.setState({ deepAnalysis: e.target.checked })} style="width:auto; margin-bottom:0; margin-right:0.5rem" />
                                    <label marginBottom="0" for="chkDeep" style="cursor:pointer; margin-bottom:0; color:#e1e1e6">Deep Analysis (Check Stems - Slow)</label>
                                </div>

                                <button class="btn" disabled=${loading}>${loading ? 'Processing...' : 'Run Analysis'}</button>
                            </form>
                        `}

                        ${activeTab === 'separate' && html`
                            <form onSubmit=${this.handleSeparate.bind(this)}>
                                <label>Input Audio File</label>
                                <select value=${this.state.separateFile} onChange=${e => this.setState({ separateFile: e.target.value })}>
                                    ${files.map(f => html`<option value=${f}>${f}</option>`)}
                                </select>
                                
                                <label>Model</label>
                                <select value=${this.state.separateModel} onChange=${e => this.setState({ separateModel: e.target.value })}>
                                    <option value="umxhq">OpenUnmix HQ (Default)</option>
                                    <option value="umxl">OpenUnmix Large</option>
                                    <option value="htdemucs">Demucs (Requires System Libs)</option>
                                </select>

                                <button class="btn" disabled=${loading}>${loading ? 'Separating...' : 'Separate Stems'}</button>
                            </form>
                        `}

                        ${activeTab === 'revert' && html`
                            <form onSubmit=${this.handleRevert.bind(this)}>
                                <label>Commit Hash</label>
                                <input type="text" placeholder="e.g. 7b36f4" value=${this.state.revertCommit} onInput=${e => this.setState({ revertCommit: e.target.value })} />
                                <small style="color: grey; display: block; margin-bottom: 1rem">Tip: Click 'Revert to this' in the sidebar to fill this.</small>
                                <button class="btn" disabled=${loading}>${loading ? 'Restoring...' : 'Revert File'}</button>
                            </form>
                        `}
                    </div>

                    <div class="card status-box" ref=${el => this.consoleRef = el}>
                       ${consoleOutput}
                    </div>
                </div>
            </div>

            <!-- Modal -->
            ${showModal && selectedCommitDetails && html`
                <div class="modal-overlay" onClick=${() => this.closeModal()}>
                    <div class="modal" onClick=${e => e.stopPropagation()}>
                        <div class="modal-header">
                            <h2>Commit Details: ${selectedCommitDetails.version}</h2>
                            <button class="close-btn" onClick=${() => this.closeModal()}>&times;</button>
                        </div>
                        <div class="modal-body">
                            <p><strong>Message:</strong> ${selectedCommitDetails.message}</p>
                            <p><strong>Date:</strong> ${new Date(selectedCommitDetails.timestamp * 1000).toLocaleString()}</p>
                            <p><strong>Commit Hash:</strong> ${selectedCommitDetails.hash}</p>
                             <p><strong>File Hash:</strong> ${selectedCommitDetails.file_hash}</p>
                            <hr style="border:0; border-top:1px solid #333; margin: 1rem 0" />
                            <h3>Diff Report</h3>
                            <pre class="report-content">${selectedCommitDetails.report_content || 'No report content available.'}</pre>
                        </div>
                    </div>
                </div>
            `}
        `;
    }

    componentDidUpdate() {
        if (this.consoleRef) {
            this.consoleRef.scrollTop = this.consoleRef.scrollHeight;
        }
    }
}

render(html`<${App} />`, document.getElementById('app'));
