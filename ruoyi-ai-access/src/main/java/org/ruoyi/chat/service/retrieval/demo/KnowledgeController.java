package org.ruoyi.chat.service.retrieval.demo;

import jakarta.validation.Valid;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import static org.ruoyi.chat.service.retrieval.demo.Models.*;

@RestController
@RequestMapping("/api/v1/libraries")
class KnowledgeController {
    private final KnowledgeService service;
    KnowledgeController(KnowledgeService service) {this.service=service;}

    @PostMapping @ResponseStatus(HttpStatus.CREATED)
    WriteResult create(@Valid @RequestBody CreateLibrary command) {return service.create(command);}
    @PostMapping("/{id}/documents") @ResponseStatus(HttpStatus.CREATED)
    WriteResult add(@PathVariable long id,@Valid @RequestBody AddDocument command) {return service.add(id,command);}
    @PatchMapping("/{id}/sharing")
    WriteResult share(@PathVariable long id,@Valid @RequestBody ShareChange command) {return service.share(id,command);}
    @GetMapping("/{id}/search")
    SearchResult search(@PathVariable long id,@RequestParam String q,@RequestParam(defaultValue="10") int limit) {
        return service.search(id,q,limit);
    }
    @GetMapping("/{id}/audit")
    List<Audit> audit(@PathVariable long id) {return service.audit(id);}
}
