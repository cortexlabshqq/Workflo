package cli

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/Kshitij-Tripathi87/workflo/apps/workflo-cli-go/internal/auth"
	"github.com/zalando/go-keyring"
)

func TestCancelRequestAndConfirmationValidation(t *testing.T) {
	for _, state := range []string{"CANCEL_REQUESTED", "CANCELLED", "COMPLETED"} {
		t.Run(state, func(t *testing.T) {
			keyring.MockInit()
			server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				if r.URL.Path == "/oauth/token" {
					fmt.Fprint(w, `{"access_token":"fixture-access","refresh_token":"next-refresh","expires_in":900,"token_type":"Bearer"}`)
					return
				}
				if r.Method != http.MethodPost || r.URL.Path != "/v2/runs/"+fixtureRun+"/cancel" || r.Header.Get("Authorization") != "Bearer fixture-access" {
					t.Error("cancellation was not bound to the authenticated run")
				}
				fmt.Fprintf(w, `{"run_id":%q,"attempt_id":%q,"state":%q,"cancel_requested":true}`, fixtureRun, fixtureAttempt, state)
			}))
			defer server.Close()
			if err := auth.NewKeyringStore().Save(auth.Session{BaseURL: server.URL, AllowInsecure: true, RefreshToken: "fixture-refresh"}); err != nil {
				t.Fatal(err)
			}
			code, out, stderr := invoke("cancel", fixtureRun, "--json")
			if state == "COMPLETED" {
				if code == 0 || out != "" {
					t.Fatal("accepted an invalid cancellation confirmation")
				}
			} else if code != 0 || stderr != "" || !strings.Contains(out, `"cancel_requested":true`) || !strings.Contains(out, state) {
				t.Fatalf("cancellation: %d %s %s", code, out, stderr)
			}
		})
	}
}

func TestCancelRejectsInvalidArgumentsBeforeOpeningVault(t *testing.T) {
	for _, args := range [][]string{{"cancel"}, {"cancel", "fixture-private-input"}, {"cancel", fixtureRun, "--output", "file"}} {
		code, out, stderr := invoke(args...)
		if code != ConfigurationError || out != "" || strings.Contains(stderr, "fixture-private-input") {
			t.Fatalf("invalid cancellation arguments: %d %s %s", code, out, stderr)
		}
	}
}
