// Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
// A screen that breaks while drawing (an answer the portal did not expect) shows this instead of a blank page
// (M27). The frame, the navigation and the assistant stay usable; changing screen, or « Réessayer », draws again.
import { Component, type ReactNode } from "react";

import { Icon } from "./Icon";

export class ScreenError extends Component<{ screen: string; children: ReactNode }, { broken: boolean }> {
  state = { broken: false };

  static getDerivedStateFromError() {
    return { broken: true };
  }

  componentDidUpdate(previous: { screen: string }) {
    if (this.state.broken && previous.screen !== this.props.screen) this.setState({ broken: false });
  }

  render() {
    if (!this.state.broken) return this.props.children;
    return (
      <main className="main">
        <div className="banner" role="alert">
          <Icon name="alert" />
          <span className="grow">Cet écran n'a pas pu s'afficher.</span>
          <button className="btn btn-sm" type="button" onClick={() => this.setState({ broken: false })}>
            Réessayer
          </button>
        </div>
      </main>
    );
  }
}
