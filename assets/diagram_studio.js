/**
 * diagram_studio.js — draw.io iframe postMessage bridge.
 *
 * draw.io embed (proto=json) message flow:
 *  init     → editor ready; we send {action:'load', xml, title} immediately.
 *  save     → user clicked Save (keep editing); we capture XML to textarea.
 *  export   → user clicked Save & Exit; we capture XML then send {action:'exit'}.
 *  autosave → periodic auto-save; we capture XML silently.
 *
 * Python side sets pending XML/title via window._dsDiagramStudio public API,
 * which queues if init hasn't fired yet and sends as soon as it does.
 */

(function () {
    'use strict';

    var _BLANK_XML = '<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/></root></mxGraphModel>';

    var _pendingXml   = null;
    var _pendingTitle = null;
    var _iframeReady  = false;

    function _getIframe() {
        return document.getElementById('ds-drawio-iframe');
    }

    function _sendToIframe(msg) {
        var iframe = _getIframe();
        if (iframe && iframe.contentWindow) {
            iframe.contentWindow.postMessage(JSON.stringify(msg), '*');
        }
    }

    /** Build a load message, attaching the pending title when available. */
    function _buildLoadMsg(xml) {
        var msg = { action: 'load', xml: xml };
        if (_pendingTitle) msg.title = _pendingTitle;
        return msg;
    }

    function _writeToTextarea(xml) {
        var ta = document.getElementById('ds-drawio-output');
        if (!ta) return;
        // React's synthetic onChange only fires when the native setter is used.
        var nativeSetter = Object.getOwnPropertyDescriptor(
            window.HTMLTextAreaElement.prototype, 'value'
        );
        if (nativeSetter && nativeSetter.set) {
            nativeSetter.set.call(ta, xml);
        } else {
            ta.value = xml;
        }
        ta.dispatchEvent(new Event('input', { bubbles: true }));
    }

    window.addEventListener('message', function (evt) {
        if (!evt.data) return;

        var msg;
        try {
            msg = typeof evt.data === 'string' ? JSON.parse(evt.data) : evt.data;
        } catch (e) {
            return;
        }

        var event = msg.event;

        if (event === 'init') {
            _iframeReady = true;
            _sendToIframe(_buildLoadMsg(_pendingXml || _BLANK_XML));
            _pendingXml = null;
        }

        // 'save' fires when the user clicks the plain Save button (no exit).
        // Capture the XML so the Dash "Save to KB" button can read it, but
        // do NOT send {action:'exit'} — the user wants to keep editing.
        if (event === 'save') {
            var savedXml = msg.xml || '';
            if (savedXml) _writeToTextarea(savedXml);
        }

        // 'export' fires when the user clicks Save & Exit.
        // Capture XML, then acknowledge with exit so draw.io clears the
        // "unsaved changes" indicator.
        if (event === 'export') {
            var exportedXml = msg.xml || '';
            _writeToTextarea(exportedXml);
            _sendToIframe({ action: 'exit' });
        }

        if (event === 'autosave') {
            var autosaveXml = msg.xml || '';
            if (autosaveXml) _writeToTextarea(autosaveXml);
        }
    });

    /**
     * Public API used by Dash clientside callbacks.
     *
     * setPendingTitle(title) — call this BEFORE setPendingXml so the title is
     *   available when the load message is built.
     *
     * setPendingXml(xml) — routes through the init-race guard: queues the XML
     *   if draw.io hasn't fired 'init' yet; sends immediately otherwise.
     */
    window._dsDiagramStudio = {
        setPendingTitle: function (title) {
            _pendingTitle = title || null;
        },
        setPendingXml: function (xml) {
            if (_iframeReady) {
                _sendToIframe(_buildLoadMsg(xml));
            } else {
                _pendingXml = xml;
            }
        },
        isReady: function () { return _iframeReady; },
    };
})();
